using System.Security.Claims;
using System.Text.Json;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Npgsql;
using OpportunityAccess.Data;
using OpportunityAccess.Models;
using OpportunityAccess.Services;

namespace OpportunityAccess.Controllers;

[Authorize(Roles = "student")]
public class StudentController : Controller
{
    private const string OnboardingSessionKey = "onboarding_data";
    private readonly IConfiguration _config;

    public StudentController(IConfiguration config) => _config = config;

    private int CurrentUserId => int.Parse(User.FindFirstValue(ClaimTypes.NameIdentifier)!);

    private OnboardingVm GetSessionOnboarding()
    {
        var raw = HttpContext.Session.GetString(OnboardingSessionKey);
        if (string.IsNullOrEmpty(raw)) return new OnboardingVm();
        return JsonSerializer.Deserialize<OnboardingVm>(raw) ?? new OnboardingVm();
    }

    private void SaveSessionOnboarding(OnboardingVm vm)
    {
        HttpContext.Session.SetString(OnboardingSessionKey, JsonSerializer.Serialize(vm));
    }

    private static bool Step1Valid(OnboardingVm vm) =>
        vm.EducationLevel is "high_school" or "undergraduate"
        && AuthService.Genders.Contains(vm.Gender)
        && AuthService.Nationalities.Contains(vm.Nationality);

    private static bool Step2Valid(NpgsqlConnection conn, OnboardingVm vm)
    {
        if (vm.EducationLevel == "high_school")
        {
            if (!int.TryParse(vm.GradeLevel, out var grade) || !int.TryParse(vm.TrackId, out var trackId) || !decimal.TryParse(vm.ScorePercent, out var score))
                return false;
            if (grade is < 10 or > 12 || score is < 0m or > 100m) return false;
            using var cmd = Db.CreateCommand(conn, "SELECT 1 FROM TRACK WHERE track_id = @id", null, ("id", trackId));
            return cmd.ExecuteScalar() is not null;
        }
        if (vm.EducationLevel == "undergraduate")
        {
            if (!int.TryParse(vm.MajorId, out var majorId) || !int.TryParse(vm.YearOfStudy, out var year) || !decimal.TryParse(vm.Gpa, out var gpa))
                return false;
            if (year is < 1 or > 5 || gpa is < 0m or > 4m) return false;
            using var cmd = Db.CreateCommand(conn, "SELECT 1 FROM MAJOR WHERE major_id = @id", null, ("id", majorId));
            return cmd.ExecuteScalar() is not null;
        }
        return false;
    }

    private IActionResult RenderOnboarding(NpgsqlConnection conn, int step, OnboardingVm vm)
    {
        vm.Step = step;
        vm.Tracks = OpportunityService.GetLookup(conn, "TRACK", "track_id");
        vm.Majors = OpportunityService.GetLookup(conn, "MAJOR", "major_id");
        vm.Interests = OpportunityService.GetLookup(conn, "INTEREST", "interest_id");
        return View("Onboarding", vm);
    }

    [HttpGet("/onboarding")]
    public IActionResult Onboarding([FromQuery] int step = 1)
    {
        using var conn = Db.OpenConnection(_config);
        if (AuthService.IsStudentOnboarded(conn, CurrentUserId))
            return Redirect("/opportunities");

        var vm = GetSessionOnboarding();
        if (step is < 1 or > 3) step = 1;
        if (step >= 2 && !Step1Valid(vm)) return Redirect("/onboarding?step=1");
        if (step == 3 && !Step2Valid(conn, vm)) return Redirect("/onboarding?step=2");
        return RenderOnboarding(conn, step, vm);
    }

    [HttpPost("/onboarding")]
    [ValidateAntiForgeryToken]
    public IActionResult OnboardingPost()
    {
        using var conn = Db.OpenConnection(_config);
        if (AuthService.IsStudentOnboarded(conn, CurrentUserId))
            return Redirect("/opportunities");

        var vm = GetSessionOnboarding();
        if (!int.TryParse(Request.Form["step"].ToString(), out var step))
            step = 1;

        if (step == 1)
        {
            var level = (Request.Form["education_level"].ToString() ?? "").Trim();
            var gender = (Request.Form["gender"].ToString() ?? "").Trim();
            var nat = (Request.Form["nationality"].ToString() ?? "").Trim();

            if (level is not ("high_school" or "undergraduate") || !AuthService.Genders.Contains(gender) || !AuthService.Nationalities.Contains(nat))
            {
                TempData["FlashError"] = "Please choose a valid education level, gender, and nationality.";
                vm.EducationLevel = level;
                vm.Gender = gender;
                vm.Nationality = nat;
                return RenderOnboarding(conn, 1, vm);
            }

            if (vm.EducationLevel != level)
            {
                vm.GradeLevel = vm.TrackId = vm.ScorePercent = "";
                vm.MajorId = vm.YearOfStudy = vm.Gpa = "";
            }
            vm.EducationLevel = level;
            vm.Gender = gender;
            vm.Nationality = nat;
            SaveSessionOnboarding(vm);
            return Redirect("/onboarding?step=2");
        }

        if (step == 2)
        {
            if (!Step1Valid(vm)) return Redirect("/onboarding?step=1");

            if (vm.EducationLevel == "high_school")
            {
                vm.GradeLevel = (Request.Form["grade_level"].ToString() ?? "").Trim();
                vm.TrackId = (Request.Form["track_id"].ToString() ?? "").Trim();
                vm.ScorePercent = (Request.Form["score_percent"].ToString() ?? "").Trim();

                if (!int.TryParse(vm.GradeLevel, out var grade) || !int.TryParse(vm.TrackId, out var trackId) || !decimal.TryParse(vm.ScorePercent, out var score))
                {
                    TempData["FlashError"] = "Please enter valid high school numbers.";
                    return RenderOnboarding(conn, 2, vm);
                }
                score = Math.Round(score, 2);
                if (grade is < 10 or > 12)
                {
                    TempData["FlashError"] = "Grade must be between 10 and 12.";
                    return RenderOnboarding(conn, 2, vm);
                }
                using (var cmd = Db.CreateCommand(conn, "SELECT 1 FROM TRACK WHERE track_id = @id", null, ("id", trackId)))
                {
                    if (cmd.ExecuteScalar() is null)
                    {
                        TempData["FlashError"] = "Selected track is invalid.";
                        return RenderOnboarding(conn, 2, vm);
                    }
                }
                if (score is < 0m or > 100m)
                {
                    TempData["FlashError"] = "Score % must be between 0 and 100.";
                    return RenderOnboarding(conn, 2, vm);
                }
                vm.ScorePercent = score.ToString("0.##");
            }
            else
            {
                vm.MajorId = (Request.Form["major_id"].ToString() ?? "").Trim();
                vm.YearOfStudy = (Request.Form["year_of_study"].ToString() ?? "").Trim();
                vm.Gpa = (Request.Form["gpa"].ToString() ?? "").Trim();

                if (!int.TryParse(vm.MajorId, out var majorId) || !int.TryParse(vm.YearOfStudy, out var year) || !decimal.TryParse(vm.Gpa, out var gpa))
                {
                    TempData["FlashError"] = "Please enter valid undergraduate numbers.";
                    return RenderOnboarding(conn, 2, vm);
                }
                gpa = Math.Round(gpa, 2);
                using (var cmd = Db.CreateCommand(conn, "SELECT 1 FROM MAJOR WHERE major_id = @id", null, ("id", majorId)))
                {
                    if (cmd.ExecuteScalar() is null)
                    {
                        TempData["FlashError"] = "Selected major is invalid.";
                        return RenderOnboarding(conn, 2, vm);
                    }
                }
                if (year is < 1 or > 5)
                {
                    TempData["FlashError"] = "Year of study must be between 1 and 5.";
                    return RenderOnboarding(conn, 2, vm);
                }
                if (gpa is < 0m or > 4m)
                {
                    TempData["FlashError"] = "GPA must be between 0 and 4.";
                    return RenderOnboarding(conn, 2, vm);
                }
                vm.Gpa = gpa.ToString("0.00");
            }

            SaveSessionOnboarding(vm);
            return Redirect("/onboarding?step=3");
        }

        if (step == 3)
        {
            if (!Step1Valid(vm) || !Step2Valid(conn, vm))
                return Redirect("/onboarding?step=1");

            var rawIds = Request.Form["interest_ids"].Where(x => x != null).Cast<string>().ToList();
            var (interestIds, err) = OpportunityService.ValidateIdList(conn, rawIds, "INTEREST", "interest_id", "interests");
            if (err is not null || interestIds is null || interestIds.Count == 0)
            {
                TempData["FlashError"] = err ?? "Please select at least one interest.";
                vm.InterestIds = rawIds;
                return RenderOnboarding(conn, 3, vm);
            }

            using var tx = conn.BeginTransaction();
            try
            {
                using (var cmd = Db.CreateCommand(conn,
                    "INSERT INTO STUDENT (user_id, gender, nationality, country, city, education_level) VALUES (@id, @g, @n, NULL, NULL, @lvl)",
                    tx, ("id", CurrentUserId), ("g", vm.Gender), ("n", vm.Nationality), ("lvl", vm.EducationLevel)))
                {
                    cmd.ExecuteNonQuery();
                }

                if (vm.EducationLevel == "high_school")
                {
                    using var cmd = Db.CreateCommand(conn,
                        "INSERT INTO HS_STUDENT (user_id, grade_level, school, score_percent, graduation_year, track_id) VALUES (@id, @gr, NULL, @sc, NULL, @tr)",
                        tx, ("id", CurrentUserId), ("gr", int.Parse(vm.GradeLevel)), ("sc", decimal.Parse(vm.ScorePercent)), ("tr", int.Parse(vm.TrackId)));
                    cmd.ExecuteNonQuery();
                }
                else
                {
                    using var cmd = Db.CreateCommand(conn,
                        "INSERT INTO UG_STUDENT (user_id, university, gpa, year_of_study, major_id) VALUES (@id, NULL, @gpa, @yr, @maj)",
                        tx, ("id", CurrentUserId), ("gpa", decimal.Parse(vm.Gpa)), ("yr", int.Parse(vm.YearOfStudy)), ("maj", int.Parse(vm.MajorId)));
                    cmd.ExecuteNonQuery();
                }

                foreach (var iid in interestIds)
                {
                    using var cmd = Db.CreateCommand(conn, "INSERT INTO STUDENT_INTEREST (student_id, interest_id) VALUES (@s, @i)", tx, ("s", CurrentUserId), ("i", iid));
                    cmd.ExecuteNonQuery();
                }

                tx.Commit();
            }
            catch (PostgresException)
            {
                tx.Rollback();
                TempData["FlashError"] = "Could not save onboarding profile. Please try again.";
                return RenderOnboarding(conn, 3, vm);
            }

            HttpContext.Session.Remove(OnboardingSessionKey);
            TempData["FlashSuccess"] = "Profile setup complete!";
            return Redirect("/opportunities");
        }

        return Redirect("/onboarding?step=1");
    }

    private static HashSet<int> GetSavedIds(NpgsqlConnection conn, int userId)
    {
        var ids = new HashSet<int>();
        using var cmd = Db.CreateCommand(conn, "SELECT opportunity_id FROM SAVED_OPPORTUNITY WHERE student_id = @id", null, ("id", userId));
        using var r = cmd.ExecuteReader();
        while (r.Read()) ids.Add(r.GetInt32(0));
        return ids;
    }

    [HttpGet("/opportunities")]
    public IActionResult Index([FromQuery] string? q = null)
    {
        using var conn = Db.OpenConnection(_config);
        if (!AuthService.IsStudentOnboarded(conn, CurrentUserId))
            return Redirect("/onboarding");

        var search = (q ?? "").Trim();
        var savedIds = GetSavedIds(conn, CurrentUserId);
        var recommended = OpportunityService.GetRecommended(conn, CurrentUserId, savedIds);
        var allOpps = OpportunityService.GetAllActive(conn, search, savedIds);

        ViewData["Query"] = search;
        ViewData["SavedCount"] = savedIds.Count;
        ViewData["Recommended"] = recommended;
        return View(allOpps);
    }

    [HttpPost("/opportunities/{opportunityId:int}/panel")]
    [ValidateAntiForgeryToken]
    public IActionResult Panel(int opportunityId)
    {
        using var conn = Db.OpenConnection(_config);
        if (!AuthService.IsStudentOnboarded(conn, CurrentUserId))
            return Forbid();

        string title = "", desc = "", status = "", catName = "", posterName = "";
        string? genderReq = null, natReq = null;
        DateOnly deadline = default;
        bool found = false;

        using (var cmd = Db.CreateCommand(conn, """
            SELECT
                o.opportunity_id, o.title, o.description, o.deadline, o.status,
                o.gender_requirement, o.nationality_requirement, c.name AS category_name,
                COALESCE(p.org_name, 'Admin (' || u.username || ')') AS poster_name
            FROM OPPORTUNITY o
            JOIN CATEGORY c ON c.category_id = o.category_id
            JOIN APP_USER u ON u.user_id = o.posted_by
            LEFT JOIN PROVIDER p ON p.user_id = o.posted_by
            WHERE o.opportunity_id = @id
            """, null, ("id", opportunityId)))
        using (var r = cmd.ExecuteReader())
        {
            if (r.Read())
            {
                found = true;
                title = r.GetString(1);
                desc = r.GetString(2);
                deadline = r.GetFieldValue<DateOnly>(3);
                status = r.GetString(4);
                genderReq = r.IsDBNull(5) ? null : r.GetString(5);
                natReq = r.IsDBNull(6) ? null : r.GetString(6);
                catName = r.GetString(7);
                posterName = r.GetString(8);
            }
        }

        if (!found) return NotFound();

        using (var viewCmd = Db.CreateCommand(conn,
            "INSERT INTO OPPORTUNITY_VIEW (viewed_at, student_id, opportunity_id) VALUES (@dt, @s, @o)",
            null, ("dt", Db.LocalNow()), ("s", CurrentUserId), ("o", opportunityId)))
        {
            viewCmd.ExecuteNonQuery();
        }

        var interests = new List<string>();
        using (var intCmd = Db.CreateCommand(conn,
            "SELECT i.name FROM OPPORTUNITY_INTEREST oi JOIN INTEREST i ON i.interest_id = oi.interest_id WHERE oi.opportunity_id = @id ORDER BY i.name",
            null, ("id", opportunityId)))
        using (var r = intCmd.ExecuteReader())
        {
            while (r.Read()) interests.Add(r.GetString(0));
        }

        bool isSaved;
        using (var saveCmd = Db.CreateCommand(conn,
            "SELECT 1 FROM SAVED_OPPORTUNITY WHERE student_id = @s AND opportunity_id = @o",
            null, ("s", CurrentUserId), ("o", opportunityId)))
        {
            isSaved = saveCmd.ExecuteScalar() is not null;
        }

        var failed = EligibilityService.GetFailedRequirements(conn, CurrentUserId, opportunityId);
        var requirements = EligibilityService.BuildRequirementsSummary(conn, opportunityId, genderReq, natReq);

        return Json(new
        {
            opportunity_id = opportunityId,
            title,
            poster = posterName,
            category = catName,
            description = desc,
            deadline = deadline.ToString("yyyy-MM-dd"),
            status,
            is_expired = deadline < Db.LocalToday(),
            interests,
            requirements,
            is_saved = isSaved,
            eligible = failed.Count == 0,
            failed_requirements = failed,
            apply_path = $"/opportunities/{opportunityId}/apply"
        });
    }

    [HttpPost("/opportunities/{opportunityId:int}/save")]
    [ValidateAntiForgeryToken]
    public IActionResult ToggleSave(int opportunityId)
    {
        using var conn = Db.OpenConnection(_config);
        if (!AuthService.IsStudentOnboarded(conn, CurrentUserId))
            return Forbid();

        using (var checkCmd = Db.CreateCommand(conn, "SELECT 1 FROM OPPORTUNITY WHERE opportunity_id = @id", null, ("id", opportunityId)))
        {
            if (checkCmd.ExecuteScalar() is null) return NotFound();
        }

        bool exists;
        using (var existsCmd = Db.CreateCommand(conn, "SELECT 1 FROM SAVED_OPPORTUNITY WHERE student_id = @s AND opportunity_id = @o", null, ("s", CurrentUserId), ("o", opportunityId)))
        {
            exists = existsCmd.ExecuteScalar() is not null;
        }

        bool saved;
        if (exists)
        {
            using var delCmd = Db.CreateCommand(conn, "DELETE FROM SAVED_OPPORTUNITY WHERE student_id = @s AND opportunity_id = @o", null, ("s", CurrentUserId), ("o", opportunityId));
            delCmd.ExecuteNonQuery();
            saved = false;
        }
        else
        {
            using var insCmd = Db.CreateCommand(conn, "INSERT INTO SAVED_OPPORTUNITY (student_id, opportunity_id) VALUES (@s, @o)", null, ("s", CurrentUserId), ("o", opportunityId));
            insCmd.ExecuteNonQuery();
            saved = true;
        }

        return Json(new { saved });
    }

    [HttpGet("/opportunities/{opportunityId:int}/apply")]
    public IActionResult Apply(int opportunityId)
    {
        using var conn = Db.OpenConnection(_config);
        if (!AuthService.IsStudentOnboarded(conn, CurrentUserId))
            return Redirect("/onboarding");

        string appUrl = "";
        DateOnly deadline = default;
        string status = "";
        bool found = false;

        using (var cmd = Db.CreateCommand(conn, "SELECT application_url, deadline, status FROM OPPORTUNITY WHERE opportunity_id = @id", null, ("id", opportunityId)))
        using (var r = cmd.ExecuteReader())
        {
            if (r.Read())
            {
                found = true;
                appUrl = r.GetString(0);
                deadline = r.GetFieldValue<DateOnly>(1);
                status = r.GetString(2);
            }
        }

        if (!found) return NotFound();

        if (status != "active")
        {
            Response.StatusCode = 403;
            ViewData["Reason"] = "This opportunity is not active.";
            ViewData["FailedRequirements"] = new List<string>();
            return View("Blocked");
        }

        if (deadline < Db.LocalToday())
        {
            Response.StatusCode = 403;
            ViewData["Reason"] = "This opportunity has expired.";
            ViewData["FailedRequirements"] = new List<string>();
            return View("Blocked");
        }

        var failed = EligibilityService.GetFailedRequirements(conn, CurrentUserId, opportunityId);
        if (failed.Count > 0)
        {
            Response.StatusCode = 403;
            ViewData["Reason"] = "You do not meet the eligibility requirements for this opportunity.";
            ViewData["FailedRequirements"] = failed;
            return View("Blocked");
        }

        using (var visitCmd = Db.CreateCommand(conn,
            "INSERT INTO LINK_VISIT (visited_at, student_id, opportunity_id) VALUES (@dt, @s, @o)",
            null, ("dt", Db.LocalNow()), ("s", CurrentUserId), ("o", opportunityId)))
        {
            visitCmd.ExecuteNonQuery();
        }

        return Redirect(appUrl);
    }

    [HttpGet("/saved")]
    public IActionResult Saved()
    {
        using var conn = Db.OpenConnection(_config);
        if (!AuthService.IsStudentOnboarded(conn, CurrentUserId))
            return Redirect("/onboarding");

        var today = Db.LocalToday();
        var list = new List<OpportunityCardVm>();

        using (var cmd = Db.CreateCommand(conn, """
            SELECT
                o.opportunity_id, o.title, o.description, o.deadline, o.status,
                c.name AS category_name,
                COALESCE(p.org_name, 'Admin (' || u.username || ')') AS poster_name,
                EXISTS(SELECT 1 FROM HS_OPPORTUNITY hs WHERE hs.opportunity_id = o.opportunity_id) AS has_hs,
                EXISTS(SELECT 1 FROM UG_OPPORTUNITY ug WHERE ug.opportunity_id = o.opportunity_id) AS has_ug
            FROM SAVED_OPPORTUNITY s
            JOIN OPPORTUNITY o ON o.opportunity_id = s.opportunity_id
            JOIN CATEGORY c ON c.category_id = o.category_id
            JOIN APP_USER u ON u.user_id = o.posted_by
            LEFT JOIN PROVIDER p ON p.user_id = o.posted_by
            WHERE s.student_id = @sid
            ORDER BY (o.deadline < @today) ASC, o.deadline ASC, o.opportunity_id ASC
            """, null, ("sid", CurrentUserId), ("today", today)))
        using (var r = cmd.ExecuteReader())
        {
            while (r.Read())
            {
                var dl = r.GetFieldValue<DateOnly>(3);
                list.Add(new OpportunityCardVm
                {
                    OpportunityId = r.GetInt32(0),
                    Title = r.GetString(1),
                    Description = r.GetString(2),
                    Deadline = dl,
                    Status = r.GetString(4),
                    CategoryName = r.GetString(5),
                    PosterName = r.GetString(6),
                    LevelsLabel = EligibilityService.FormatLevelsLabel(r.GetBoolean(7), r.GetBoolean(8)),
                    IsExpired = dl < today,
                    IsSaved = true,
                });
            }
        }

        ViewData["SavedCount"] = list.Count;
        return View(list);
    }
}
