from pathlib import Path
import re
import subprocess
import uuid

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles


BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"
UPLOADS_DIR = BASE_DIR / "uploads"
RESULTS_DIR = BASE_DIR / "results"
EXEC_PATH = BASE_DIR / "phase2.exe"
SAMPLE_INPUT_PATH = PROJECT_DIR / "tests" / "test1_official_sample.txt"

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB safety limit
EXEC_TIMEOUT_SECONDS = 15
INTERACTIVE_ENTER_BUFFER = "\n" * 100000

UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="University IT Support Management System")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Stores the latest successfully parsed simulation result in memory
latest_result = None


def parse_and_validate_input(text: str) -> dict:
    """Validate the input file format and extract ticket/technician metadata."""
    tokens = text.split()
    if not tokens:
        raise ValueError("Input file is empty.")

    idx = 0
    total = len(tokens)

    def read_int(min_val: int = 0) -> int:
        nonlocal idx
        if idx >= total:
            raise ValueError("Unexpected end of input file.")
        try:
            val = int(tokens[idx])
        except ValueError as exc:
            raise ValueError("Expected an integer value in input file.") from exc
        if val < min_val:
            raise ValueError("Negative or out-of-range integer in input file.")
        idx += 1
        return val

    # 1. Locations
    loc_count = read_int(0)
    if idx + loc_count > total:
        raise ValueError("Incomplete location list in input file.")
    idx += loc_count

    # 2. Problem configurations
    prob_count = read_int(0)
    for _ in range(prob_count):
        if idx >= total or tokens[idx] not in ("B", "H"):
            raise ValueError("Invalid problem category (expected B or H).")
        idx += 1
        read_int(1)

    # 3. Technicians (ST IDs 1..st_count, GT IDs st_count+1..st_count+gt_count)
    st_count = read_int(0)
    gt_count = read_int(0)
    st_ids = list(range(1, st_count + 1))
    gt_ids = list(range(st_count + 1, st_count + gt_count + 1))

    # 4. Ticket requests
    req_count = read_int(0)
    tickets_by_id = {}
    for _ in range(req_count):
        if idx >= total:
            raise ValueError("Incomplete ticket record in input file.")
        req_type = tokens[idx]
        idx += 1
        if req_type not in ("NR", "SR", "UR"):
            raise ValueError("Invalid ticket type (expected NR, SR, or UR).")
        qt = read_int(0)
        rid = read_int(1)
        read_int(1)  # LID
        read_int(1)  # PC
        pr = read_int(1) if req_type == "UR" else 0
        tickets_by_id[rid] = {
            "id": rid,
            "type": req_type,
            "arrival": qt,
            "priority": pr,
        }

    # 5. Cancellation events
    cancel_count = read_int(0)
    for _ in range(cancel_count):
        read_int(0)  # CT
        read_int(1)  # RID

    return {
        "st_count": st_count,
        "gt_count": gt_count,
        "st_ids": st_ids,
        "gt_ids": gt_ids,
        "total_requests": req_count,
        "tickets_by_id": tickets_by_id,
    }


def parse_id_list(text: str) -> list:
    """Parse space-separated integer IDs or 'none' into a list of ints."""
    cleaned = text.strip()
    if not cleaned or cleaned.lower() == "none":
        return []
    return [int(tok) for tok in cleaned.split()]


def parse_interactive_stdout(stdout_text: str, input_info: dict, completed_by_id: dict) -> list:
    """Parse minute-by-minute snapshots from phase2.exe Interactive Mode stdout."""
    st_ids = input_info["st_ids"]
    gt_ids = input_info["gt_ids"]
    tickets_by_id = input_info["tickets_by_id"]

    # Initial Minute 0 state (before Minute 1 runs)
    snapshots = [
        {
            "minute": 0,
            "ur_queue": [],
            "sr_queue": [],
            "nr_queue": [],
            "avail_gt": list(gt_ids),
            "avail_st": list(st_ids),
            "busy_techs": [],
            "completed": [],
            "cancelled": [],
            "cancelled_count": 0,
            "events": [],
            "kpi": {
                "total": 0,
                "waiting": 0,
                "progress": 0,
                "completed": 0,
                "cancelled": 0,
                "availTechs": len(st_ids) + len(gt_ids),
            },
        }
    ]

    prev_waiting_ids = set()
    prev_busy_by_tid = {}
    prev_completed_ids = set()
    prev_cancelled_ids = set()
    cancelled_records = []
    event_history = []

    blocks = re.split(r"Minute:\s*(\d+)\r?\n", stdout_text)
    for i in range(1, len(blocks), 2):
        minute_num = int(blocks[i])
        body = blocks[i + 1] if i + 1 < len(blocks) else ""

        ur_match = re.search(r"Waiting UR \(priority, QT, RID\):\s*(.+)", body)
        sr_match = re.search(r"Waiting SR \(FCFS\):\s*(.+)", body)
        nr_match = re.search(r"Waiting NR \(FCFS\):\s*(.+)", body)
        comp_match = re.search(r"Completed \(FT, RID order\):\s*(.+)", body)
        canc_match = re.search(r"Accepted cancellations:\s*(\d+)\s*\[(.*?)\]", body)

        ur_ids = parse_id_list(ur_match.group(1)) if ur_match else []
        sr_ids = parse_id_list(sr_match.group(1)) if sr_match else []
        nr_ids = parse_id_list(nr_match.group(1)) if nr_match else []
        comp_ids = parse_id_list(comp_match.group(1)) if comp_match else []
        canc_count = int(canc_match.group(1)) if canc_match else 0
        canc_ids = parse_id_list(canc_match.group(2)) if canc_match else []

        busy_techs = []
        work_section = re.search(
            r"Working technicians:\r?\n(.*?)(?=\r?\nCompleted \(FT, RID order\):)",
            body,
            re.DOTALL,
        )
        if work_section:
            for line in work_section.group(1).splitlines():
                stripped = line.strip()
                if not stripped or stripped == "none":
                    continue
                m = re.match(
                    r"^(ST|GT)\s+(\d+)\s*->\s*(UR|SR|NR)\s+(\d+)\s*\|\s*(\S+)\s*\|\s*PC\s+(\d+)\s*\(([^)]+)\)\s*\|\s*ST\s+(\d+)\s*\|\s*FT\s+(\d+)$",
                    stripped,
                )
                if m:
                    busy_techs.append(
                        {
                            "id": int(m.group(2)),
                            "type": m.group(1),
                            "ticketId": int(m.group(4)),
                            "startTime": int(m.group(8)),
                            "finishTime": int(m.group(9)),
                        }
                    )

        busy_ids = {t["id"] for t in busy_techs}
        avail_st = [tid for tid in st_ids if tid not in busy_ids]
        avail_gt = [tid for tid in gt_ids if tid not in busy_ids]

        ur_queue = [
            {
                "id": rid,
                "priority": tickets_by_id.get(rid, {}).get("priority", 0),
                "arrival": tickets_by_id.get(rid, {}).get("arrival", minute_num),
            }
            for rid in ur_ids
        ]
        sr_queue = [
            {
                "id": rid,
                "arrival": tickets_by_id.get(rid, {}).get("arrival", minute_num),
            }
            for rid in sr_ids
        ]
        nr_queue = [
            {
                "id": rid,
                "arrival": tickets_by_id.get(rid, {}).get("arrival", minute_num),
            }
            for rid in nr_ids
        ]

        # Track newly cancelled tickets at this minute
        curr_cancelled_set = set(canc_ids)
        newly_cancelled = [rid for rid in canc_ids if rid not in prev_cancelled_ids]
        for rid in newly_cancelled:
            cancelled_records.insert(0, {"id": rid, "time": minute_num})

        # Build completed rows for all tickets completed so far
        completed_rows = []
        for rid in comp_ids:
            out_row = completed_by_id.get(rid)
            if out_row:
                completed_rows.append(
                    {
                        "id": out_row["RID"],
                        "techId": out_row["TID"],
                        "arrival": out_row["QT"],
                        "start": out_row["ST"],
                        "finish": out_row["FT"],
                    }
                )

        # Build exact events log for this minute in simulation event order
        curr_waiting_ids = set(ur_ids) | set(sr_ids) | set(nr_ids)
        curr_busy_by_tid = {t["id"]: t for t in busy_techs}
        curr_completed_set = set(comp_ids)

        minute_events = []
        # 1. Completions at this minute
        for rid in comp_ids:
            if rid not in prev_completed_ids:
                minute_events.append(
                    {"minute": minute_num, "text": f"Ticket #{rid} completed.", "kind": "success"}
                )
        # 2. Arrivals at this minute
        for rid, tinfo in tickets_by_id.items():
            if tinfo["arrival"] == minute_num:
                minute_events.append(
                    {"minute": minute_num, "text": f"Ticket #{rid} arrived.", "kind": "info"}
                )
        # 3. Cancellations at this minute
        for rid in newly_cancelled:
            minute_events.append(
                {"minute": minute_num, "text": f"Ticket #{rid} cancelled.", "kind": "error"}
            )
        # 4. Assignments started at this minute
        for tid, binfo in curr_busy_by_tid.items():
            prev_b = prev_busy_by_tid.get(tid)
            if binfo["startTime"] == minute_num and (
                prev_b is None or prev_b["ticketId"] != binfo["ticketId"]
            ):
                minute_events.append(
                    {
                        "minute": minute_num,
                        "text": f"Ticket #{binfo['ticketId']} assigned to Technician #{tid}.",
                        "kind": "info",
                    }
                )

        for ev in minute_events:
            event_history.insert(0, ev)

        waiting_count = len(ur_queue) + len(sr_queue) + len(nr_queue)
        progress_count = len(busy_techs)
        arrived_count = waiting_count + progress_count + len(completed_rows) + canc_count

        snapshots.append(
            {
                "minute": minute_num,
                "ur_queue": ur_queue,
                "sr_queue": sr_queue,
                "nr_queue": nr_queue,
                "avail_gt": avail_gt,
                "avail_st": avail_st,
                "busy_techs": busy_techs,
                "completed": completed_rows,
                "cancelled": list(cancelled_records),
                "cancelled_count": canc_count,
                "events": list(event_history),
                "kpi": {
                    "total": arrived_count,
                    "waiting": waiting_count,
                    "progress": progress_count,
                    "completed": len(completed_rows),
                    "cancelled": canc_count,
                    "availTechs": len(avail_st) + len(avail_gt),
                },
            }
        )

        prev_waiting_ids = curr_waiting_ids
        prev_busy_by_tid = curr_busy_by_tid
        prev_completed_ids = curr_completed_set
        prev_cancelled_ids = curr_cancelled_set

    return snapshots


def parse_output_file(
    content: str,
    original_filename: str,
    output_filename: str,
    mode: str,
    input_info: dict,
    stdout_text: str,
) -> dict:
    """Parse the official C++ output file into structured JSON without inventing values."""
    lines = [line.strip() for line in content.splitlines() if line.strip()]
    if not lines:
        raise ValueError("Output file is empty.")

    expected_header = "FT RID QT WT ST AT TID LID"
    if lines[0] != expected_header:
        raise ValueError("Unexpected output file header.")

    columns = expected_header.split()
    completed_tickets = []
    completed_by_id = {}
    idx = 1

    while idx < len(lines) and not lines[idx].startswith("Requests:"):
        parts = lines[idx].split()
        if len(parts) != 8:
            raise ValueError("Unexpected ticket row format in output file.")
        try:
            values = [int(p) for p in parts]
        except ValueError as exc:
            raise ValueError("Non-integer value in completed ticket row.") from exc
        row = dict(zip(columns, values))
        completed_tickets.append(row)
        completed_by_id[row["RID"]] = row
        idx += 1

    summary_text = "\n".join(lines[idx:])

    req_match = re.search(
        r"^Requests:\s*(\d+)\s*\[NR:\s*(\d+),\s*SR:\s*(\d+),\s*UR:\s*(\d+)\]",
        summary_text,
        re.MULTILINE,
    )
    comp_match = re.search(
        r"^Completed:\s*(\d+)\s*\[NR:\s*(\d+),\s*SR:\s*(\d+),\s*UR:\s*(\d+)\]",
        summary_text,
        re.MULTILINE,
    )
    canc_match = re.search(r"^Cancelled:\s*(\d+)", summary_text, re.MULTILINE)
    loc_match = re.search(r"^Locations:\s*(\d+)", summary_text, re.MULTILINE)
    tech_match = re.search(
        r"^Technicians:\s*(\d+)\s*\[Specialist:\s*(\d+),\s*General:\s*(\d+)\]",
        summary_text,
        re.MULTILINE,
    )
    wt_match = re.search(r"^Average waiting time:\s*([0-9.]+)", summary_text, re.MULTILINE)
    rt_match = re.search(r"^Average resolution time:\s*([0-9.]+)", summary_text, re.MULTILINE)
    bt_match = re.search(r"^Average busy time:\s*([0-9.]+)", summary_text, re.MULTILINE)
    sim_match = re.search(r"^Simulation time:\s*(\d+)", summary_text, re.MULTILINE)
    util_match = re.search(r"^Average utili[sz]ation:\s*([0-9.]+%)", summary_text, re.MULTILINE)

    if not all([req_match, comp_match, canc_match, tech_match, wt_match, rt_match, bt_match, sim_match, util_match]):
        raise ValueError("Missing required statistics in output file.")

    indiv_line = re.search(r"^Individual busy times:\s*(.+)$", summary_text, re.MULTILINE)
    individual_busy_times = None
    total_busy_time = None
    if indiv_line:
        indiv_text = indiv_line.group(1)
        pairs = re.findall(r"technician\s+(\d+)\s*=\s*(\d+)", indiv_text)
        individual_busy_times = [
            {"technician_id": int(tid), "busy_time": int(bt)} for tid, bt in pairs
        ]
        total_match = re.search(r"Total\s*=\s*(\d+)\s*minutes", indiv_text)
        if total_match:
            total_busy_time = int(total_match.group(1))

    if mode == "I":
        minutes = parse_interactive_stdout(stdout_text, input_info, completed_by_id)
    else:
        sim_time = int(sim_match.group(1))
        total_reqs = int(req_match.group(1))
        comp_count = int(comp_match.group(1))
        canc_count = int(canc_match.group(1))
        st_ids = input_info["st_ids"]
        gt_ids = input_info["gt_ids"]
        completed_rows = [
            {
                "id": r["RID"],
                "techId": r["TID"],
                "arrival": r["QT"],
                "start": r["ST"],
                "finish": r["FT"],
            }
            for r in completed_tickets
        ]
        minutes = [
            {
                "minute": sim_time,
                "ur_queue": [],
                "sr_queue": [],
                "nr_queue": [],
                "avail_gt": list(gt_ids),
                "avail_st": list(st_ids),
                "busy_techs": [],
                "completed": completed_rows,
                "cancelled": [],
                "cancelled_count": canc_count,
                "events": [
                    {
                        "minute": sim_time,
                        "text": f"Silent simulation completed ({comp_count} completed, {canc_count} cancelled).",
                        "kind": "success",
                    }
                ],
                "kpi": {
                    "total": total_reqs,
                    "waiting": 0,
                    "progress": 0,
                    "completed": comp_count,
                    "cancelled": canc_count,
                    "availTechs": len(st_ids) + len(gt_ids),
                },
            }
        ]

    return {
        "filename": original_filename,
        "output_filename": output_filename,
        "mode": mode,
        "minutes": minutes,
        "summary": {
            "total_requests": int(req_match.group(1)),
            "completed_requests": int(comp_match.group(1)),
            "cancelled_requests": int(canc_match.group(1)),
            "simulation_time": int(sim_match.group(1)),
            "locations_count": int(loc_match.group(1)) if loc_match else None,
        },
        "tickets": {
            "total_nr": int(req_match.group(2)),
            "total_sr": int(req_match.group(3)),
            "total_ur": int(req_match.group(4)),
            "completed_nr": int(comp_match.group(2)),
            "completed_sr": int(comp_match.group(3)),
            "completed_ur": int(comp_match.group(4)),
        },
        "performance": {
            "average_waiting_time": wt_match.group(1),
            "average_resolution_time": rt_match.group(1),
            "average_busy_time": bt_match.group(1),
            "average_utilization": util_match.group(1),
        },
        "technicians": {
            "total": int(tech_match.group(1)),
            "specialist": int(tech_match.group(2)),
            "general": int(tech_match.group(3)),
            "total_busy_time": total_busy_time,
            "individual_busy_times": individual_busy_times,
        },
        "columns": columns,
        "completed_tickets": completed_tickets,
    }


@app.get("/", response_class=HTMLResponse)
def read_index():
    index_file = TEMPLATES_DIR / "index.html"
    if not index_file.is_file():
        raise HTTPException(status_code=500, detail="Dashboard template not found.")
    return HTMLResponse(content=index_file.read_text(encoding="utf-8"))


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "executable_ready": EXEC_PATH.is_file(),
    }


@app.get("/sample")
def get_sample_input():
    if SAMPLE_INPUT_PATH.is_file():
        return PlainTextResponse(content=SAMPLE_INPUT_PATH.read_text(encoding="utf-8"))
    fallback = "3\nCSAI LAB1 ADMIN\n3\nB 3\nB 4\nH 5\n1 2\n4\nNR 1 1 1 1\nSR 1 2 2 3\nUR 1 3 3 1 9\nNR 2 4 2 1\n1\n3 4\n"
    return PlainTextResponse(content=fallback)


@app.get("/results")
def get_latest_results():
    if latest_result is None:
        return JSONResponse(status_code=404, content={"detail": "No simulation results available yet."})
    return latest_result


@app.post("/run")
async def run_simulation(
    file: UploadFile = File(...),
    mode: str = Form("I"),
    output_filename: str = Form("output.txt"),
):
    global latest_result

    if not EXEC_PATH.is_file():
        raise HTTPException(status_code=500, detail="Simulation executable is missing.")

    selected_mode = mode.strip().upper()
    if selected_mode not in ("I", "S"):
        raise HTTPException(status_code=400, detail="Invalid mode. Choose Interactive (I) or Silent (S).")

    filename = file.filename or "input.txt"
    if not filename.lower().endswith(".txt"):
        raise HTTPException(status_code=400, detail="Please upload a valid .txt input file.")

    safe_output_name = Path(output_filename.strip() or "output.txt").name
    if not safe_output_name:
        safe_output_name = "output.txt"

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="Uploaded file exceeds the 5 MB limit.")

    try:
        text_content = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="Input file must be valid UTF-8 text.") from exc

    try:
        input_info = parse_and_validate_input(text_content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid input file: {exc}") from exc

    run_id = uuid.uuid4().hex[:12]
    rel_input = f"uploads/input_{run_id}.txt"
    rel_output = f"results/output_{run_id}.txt"
    abs_input = BASE_DIR / rel_input
    abs_output = BASE_DIR / rel_output

    abs_input.write_text(text_content, encoding="utf-8")

    if selected_mode == "I":
        stdin_payload = f"I\n{rel_input}\n{rel_output}\n{INTERACTIVE_ENTER_BUFFER}"
    else:
        stdin_payload = f"S\n{rel_input}\n{rel_output}\n"

    try:
        proc = subprocess.run(
            [str(EXEC_PATH)],
            input=stdin_payload,
            text=True,
            cwd=str(BASE_DIR),
            capture_output=True,
            timeout=EXEC_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(status_code=504, detail="Simulation timed out before completing.") from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Unable to start the simulation executable.") from exc

    if proc.returncode != 0:
        raise HTTPException(status_code=500, detail="Simulation process exited with an error.")

    stdout_text = proc.stdout or ""
    if (
        "Invalid ticket type!" in stdout_text
        or "Error opening file!" in stdout_text
        or "Failed to create output file" in stdout_text
        or not abs_output.is_file()
    ):
        raise HTTPException(
            status_code=400,
            detail="Simulation could not complete with the provided input file.",
        )

    try:
        output_text = abs_output.read_text(encoding="utf-8")
        parsed = parse_output_file(
            output_text,
            Path(filename).name,
            safe_output_name,
            selected_mode,
            input_info,
            stdout_text,
        )
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=500, detail="Failed to parse the generated simulation output.") from exc

    latest_result = parsed
    return parsed
