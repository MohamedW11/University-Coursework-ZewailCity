using System.Security.Claims;
using System.Text.Json;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Npgsql;
using OpportunityAccess.Data;
using OpportunityAccess.Models;
using OpportunityAccess.Services;

namespace OpportunityAccess.Controllers
{
    [Authorize(Roles = "student")]
    public class StudentController : Controller
    {
        private const string OnboardingSessionKey = "onboarding_data";
        private readonly IConfiguration _config;

        public StudentController(IConfiguration config)
        {
            _config = config;
        }

        private int GetCurrentUserId()
        {
            return int.Parse(User.FindFirstValue(ClaimTypes.NameIdentifier)!);
        }

        private OnboardingVm GetSessionOnboarding()
        {
            string? raw = HttpContext.Session.GetString(OnboardingSessionKey);
            if (string.IsNullOrEmpty(raw))
            {
                return new OnboardingVm();
            }
            OnboardingVm? loaded = JsonSerializer.Deserialize<OnboardingVm>(raw);
            if (loaded == null)
            {
                return new OnboardingVm();
            }
            return loaded;
        }

        private void SaveSessionOnboarding(OnboardingVm vm)
        {
            HttpContext.Session.SetString(OnboardingSessionKey, JsonSerializer.Serialize(vm));
        }

        private static bool Step1Valid(OnboardingVm vm)
        {
            if (vm.EducationLevel != "high_school" && vm.EducationLevel != "undergraduate")
            {
                return false;
            }
            if (!OpportunityService.ContainsString(AuthService.Genders, vm.Gender))
            {
                return false;
            }
            if (!OpportunityService.ContainsString(AuthService.Nationalities, vm.Nationality))
            {
                return false;
            }
            return true;
        }

        private static bool Step2Valid(NpgsqlConnection conn, OnboardingVm vm)
        {
            if (vm.EducationLevel == "high_school")
            {
                int grade;
                int trackId;
                decimal score;
                if (!int.TryParse(vm.GradeLevel, out grade) || !int.TryParse(vm.TrackId, out trackId) || !decimal.TryParse(vm.ScorePercent, out score))
                {
                    return false;
                }
                if (grade < 10 || grade > 12 || score < 0m || score > 100m)
                {
                    return false;
                }
                using (NpgsqlCommand cmd = new NpgsqlCommand("SELECT 1 FROM TRACK WHERE track_id = @id", conn))
                {
                    Db.AddParam(cmd, "id", trackId);
                    return cmd.ExecuteScalar() != null;
                }
            }
            if (vm.EducationLevel == "undergraduate")
            {
                int majorId;
                int year;
                decimal gpa;
                if (!int.TryParse(vm.MajorId, out majorId) || !int.TryParse(vm.YearOfStudy, out year) || !decimal.TryParse(vm.Gpa, out gpa))
                {
                    return false;
                }
                if (year < 1 || year > 5 || gpa < 0m || gpa > 4m)
                {
                    return false;
                }
                using (NpgsqlCommand cmd = new NpgsqlCommand("SELECT 1 FROM MAJOR WHERE major_id = @id", conn))
                {
                    Db.AddParam(cmd, "id", majorId);
                    return cmd.ExecuteScalar() != null;
                }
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
            using (NpgsqlConnection conn = Db.OpenConnection(_config))
            {
                if (AuthService.IsStudentOnboarded(conn, GetCurrentUserId()))
                {
                    return Redirect("/opportunities");
                }

                OnboardingVm vm = GetSessionOnboarding();
                if (step < 1 || step > 3)
                {
                    step = 1;
                }
                if (step >= 2 && !Step1Valid(vm))
                {
                    return Redirect("/onboarding?step=1");
                }
                if (step == 3 && !Step2Valid(conn, vm))
                {
                    return Redirect("/onboarding?step=2");
                }
                return RenderOnboarding(conn, step, vm);
            }
        }

        [HttpPost("/onboarding")]
        [ValidateAntiForgeryToken]
        public IActionResult OnboardingPost()
        {
            using (NpgsqlConnection conn = Db.OpenConnection(_config))
            {
                if (AuthService.IsStudentOnboarded(conn, GetCurrentUserId()))
                {
                    return Redirect("/opportunities");
                }

                OnboardingVm vm = GetSessionOnboarding();
                int step;
                if (!int.TryParse(Request.Form["step"].ToString(), out step))
                {
                    step = 1;
                }

                if (step == 1)
                {
                    string level = Request.Form["education_level"].ToString().Trim();
                    string gender = Request.Form["gender"].ToString().Trim();
                    string nat = Request.Form["nationality"].ToString().Trim();

                    bool validLevel = (level == "high_school" || level == "undergraduate");
                    bool validGender = OpportunityService.ContainsString(AuthService.Genders, gender);
                    bool validNat = OpportunityService.ContainsString(AuthService.Nationalities, nat);

                    if (!validLevel || !validGender || !validNat)
                    {
                        TempData["FlashError"] = "Please choose a valid education level, gender, and nationality.";
                        vm.EducationLevel = level;
                        vm.Gender = gender;
                        vm.Nationality = nat;
                        return RenderOnboarding(conn, 1, vm);
                    }

                    if (vm.EducationLevel != level)
                    {
                        vm.GradeLevel = "";
                        vm.TrackId = "";
                        vm.ScorePercent = "";
                        vm.MajorId = "";
                        vm.YearOfStudy = "";
                        vm.Gpa = "";
                    }
                    vm.EducationLevel = level;
                    vm.Gender = gender;
                    vm.Nationality = nat;
                    SaveSessionOnboarding(vm);
                    return Redirect("/onboarding?step=2");
                }

                if (step == 2)
                {
                    if (!Step1Valid(vm))
                    {
                        return Redirect("/onboarding?step=1");
                    }

                    if (vm.EducationLevel == "high_school")
                    {
                        vm.GradeLevel = Request.Form["grade_level"].ToString().Trim();
                        vm.TrackId = Request.Form["track_id"].ToString().Trim();
                        vm.ScorePercent = Request.Form["score_percent"].ToString().Trim();

                        int grade;
                        int trackId;
                        decimal score;
                        if (!int.TryParse(vm.GradeLevel, out grade) || !int.TryParse(vm.TrackId, out trackId) || !decimal.TryParse(vm.ScorePercent, out score))
                        {
                            TempData["FlashError"] = "Please enter valid high school numbers.";
                            return RenderOnboarding(conn, 2, vm);
                        }
                        score = Math.Round(score, 2);
                        if (grade < 10 || grade > 12)
                        {
                            TempData["FlashError"] = "Grade must be between 10 and 12.";
                            return RenderOnboarding(conn, 2, vm);
                        }
                        using (NpgsqlCommand cmd = new NpgsqlCommand("SELECT 1 FROM TRACK WHERE track_id = @id", conn))
                        {
                            Db.AddParam(cmd, "id", trackId);
                            if (cmd.ExecuteScalar() == null)
                            {
                                TempData["FlashError"] = "Selected track is invalid.";
                                return RenderOnboarding(conn, 2, vm);
                            }
                        }
                        if (score < 0m || score > 100m)
                        {
                            TempData["FlashError"] = "Score % must be between 0 and 100.";
                            return RenderOnboarding(conn, 2, vm);
                        }
                        vm.ScorePercent = score.ToString("0.##");
                    }
                    else
                    {
                        vm.MajorId = Request.Form["major_id"].ToString().Trim();
                        vm.YearOfStudy = Request.Form["year_of_study"].ToString().Trim();
                        vm.Gpa = Request.Form["gpa"].ToString().Trim();

                        int majorId;
                        int year;
                        decimal gpa;
                        if (!int.TryParse(vm.MajorId, out majorId) || !int.TryParse(vm.YearOfStudy, out year) || !decimal.TryParse(vm.Gpa, out gpa))
                        {
                            TempData["FlashError"] = "Please enter valid undergraduate numbers.";
                            return RenderOnboarding(conn, 2, vm);
                        }
                        gpa = Math.Round(gpa, 2);
                        using (NpgsqlCommand cmd = new NpgsqlCommand("SELECT 1 FROM MAJOR WHERE major_id = @id", conn))
                        {
                            Db.AddParam(cmd, "id", majorId);
                            if (cmd.ExecuteScalar() == null)
                            {
                                TempData["FlashError"] = "Selected major is invalid.";
                                return RenderOnboarding(conn, 2, vm);
                            }
                        }
                        if (year < 1 || year > 5)
                        {
                            TempData["FlashError"] = "Year of study must be between 1 and 5.";
                            return RenderOnboarding(conn, 2, vm);
                        }
                        if (gpa < 0m || gpa > 4m)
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
                    {
                        return Redirect("/onboarding?step=1");
                    }

                    List<string> rawIds = OpportunityService.ReadFormList(Request.Form, "interest_ids");
                    IdValidationResult valResult = OpportunityService.ValidateIdList(conn, rawIds, "INTEREST", "interest_id", "interests");
                    if (valResult.Error != null || valResult.Ids == null || valResult.Ids.Count == 0)
                    {
                        TempData["FlashError"] = valResult.Error != null ? valResult.Error : "Please select at least one interest.";
                        vm.InterestIds = rawIds;
                        return RenderOnboarding(conn, 3, vm);
                    }

                    using (NpgsqlTransaction tx = conn.BeginTransaction())
                    {
                        try
                        {
                            using (NpgsqlCommand cmd = new NpgsqlCommand(
                                "INSERT INTO STUDENT (user_id, gender, nationality, country, city, education_level) VALUES (@id, @g, @n, NULL, NULL, @lvl)",
                                conn, tx))
                            {
                                Db.AddParam(cmd, "id", GetCurrentUserId());
                                Db.AddParam(cmd, "g", vm.Gender);
                                Db.AddParam(cmd, "n", vm.Nationality);
                                Db.AddParam(cmd, "lvl", vm.EducationLevel);
                                cmd.ExecuteNonQuery();
                            }

                            if (vm.EducationLevel == "high_school")
                            {
                                using (NpgsqlCommand cmd = new NpgsqlCommand(
                                    "INSERT INTO HS_STUDENT (user_id, grade_level, school, score_percent, graduation_year, track_id) VALUES (@id, @gr, NULL, @sc, NULL, @tr)",
                                    conn, tx))
                                {
                                    Db.AddParam(cmd, "id", GetCurrentUserId());
                                    Db.AddParam(cmd, "gr", int.Parse(vm.GradeLevel));
                                    Db.AddParam(cmd, "sc", decimal.Parse(vm.ScorePercent));
                                    Db.AddParam(cmd, "tr", int.Parse(vm.TrackId));
                                    cmd.ExecuteNonQuery();
                                }
                            }
                            else
                            {
                                using (NpgsqlCommand cmd = new NpgsqlCommand(
                                    "INSERT INTO UG_STUDENT (user_id, university, gpa, year_of_study, major_id) VALUES (@id, NULL, @gpa, @yr, @maj)",
                                    conn, tx))
                                {
                                    Db.AddParam(cmd, "id", GetCurrentUserId());
                                    Db.AddParam(cmd, "gpa", decimal.Parse(vm.Gpa));
                                    Db.AddParam(cmd, "yr", int.Parse(vm.YearOfStudy));
                                    Db.AddParam(cmd, "maj", int.Parse(vm.MajorId));
                                    cmd.ExecuteNonQuery();
                                }
                            }

                            foreach (int iid in valResult.Ids)
                            {
                                using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO STUDENT_INTEREST (student_id, interest_id) VALUES (@s, @i)", conn, tx))
                                {
                                    Db.AddParam(cmd, "s", GetCurrentUserId());
                                    Db.AddParam(cmd, "i", iid);
                                    cmd.ExecuteNonQuery();
                                }
                            }

                            tx.Commit();
                        }
                        catch (PostgresException)
                        {
                            tx.Rollback();
                            TempData["FlashError"] = "Could not save onboarding profile. Please try again.";
                            return RenderOnboarding(conn, 3, vm);
                        }
                    }

                    HttpContext.Session.Remove(OnboardingSessionKey);
                    TempData["FlashSuccess"] = "Profile setup complete!";
                    return Redirect("/opportunities");
                }

                return Redirect("/onboarding?step=1");
            }
        }

        private static HashSet<int> GetSavedIds(NpgsqlConnection conn, int userId)
        {
            HashSet<int> ids = new HashSet<int>();
            using (NpgsqlCommand cmd = new NpgsqlCommand("SELECT opportunity_id FROM SAVED_OPPORTUNITY WHERE student_id = @id", conn))
            {
                Db.AddParam(cmd, "id", userId);
                using (NpgsqlDataReader r = cmd.ExecuteReader())
                {
                    while (r.Read())
                    {
                        ids.Add(r.GetInt32(0));
                    }
                }
            }
            return ids;
        }

        [HttpGet("/opportunities")]
        public IActionResult Index([FromQuery] string? q = null)
        {
            using (NpgsqlConnection conn = Db.OpenConnection(_config))
            {
                if (!AuthService.IsStudentOnboarded(conn, GetCurrentUserId()))
                {
                    return Redirect("/onboarding");
                }

                string search = (q == null ? "" : q).Trim();
                HashSet<int> savedIds = GetSavedIds(conn, GetCurrentUserId());
                List<OpportunityCardVm> recommended = OpportunityService.GetRecommended(conn, GetCurrentUserId(), savedIds);
                List<OpportunityCardVm> allOpps = OpportunityService.GetAllActive(conn, search, savedIds);

                ViewData["Query"] = search;
                ViewData["SavedCount"] = savedIds.Count;
                ViewData["Recommended"] = recommended;
                return View(allOpps);
            }
        }

        [HttpPost("/opportunities/{opportunityId:int}/panel")]
        [ValidateAntiForgeryToken]
        public IActionResult Panel(int opportunityId)
        {
            using (NpgsqlConnection conn = Db.OpenConnection(_config))
            {
                if (!AuthService.IsStudentOnboarded(conn, GetCurrentUserId()))
                {
                    return Forbid();
                }

                string title = "";
                string desc = "";
                string status = "";
                string catName = "";
                string posterName = "";
                string? genderReq = null;
                string? natReq = null;
                DateOnly deadline = default(DateOnly);
                bool found = false;

                string sql =
                    "SELECT " +
                    "o.opportunity_id, o.title, o.description, o.deadline, o.status, " +
                    "o.gender_requirement, o.nationality_requirement, c.name AS category_name, " +
                    "COALESCE(p.org_name, 'Admin (' || u.username || ')') AS poster_name " +
                    "FROM OPPORTUNITY o " +
                    "JOIN CATEGORY c ON c.category_id = o.category_id " +
                    "JOIN APP_USER u ON u.user_id = o.posted_by " +
                    "LEFT JOIN PROVIDER p ON p.user_id = o.posted_by " +
                    "WHERE o.opportunity_id = @id";

                using (NpgsqlCommand cmd = new NpgsqlCommand(sql, conn))
                {
                    Db.AddParam(cmd, "id", opportunityId);
                    using (NpgsqlDataReader r = cmd.ExecuteReader())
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
                }

                if (!found)
                {
                    return NotFound();
                }

                using (NpgsqlCommand viewCmd = new NpgsqlCommand(
                    "INSERT INTO OPPORTUNITY_VIEW (viewed_at, student_id, opportunity_id) VALUES (@dt, @s, @o)",
                    conn))
                {
                    Db.AddParam(viewCmd, "dt", Db.LocalNow());
                    Db.AddParam(viewCmd, "s", GetCurrentUserId());
                    Db.AddParam(viewCmd, "o", opportunityId);
                    viewCmd.ExecuteNonQuery();
                }

                List<string> interests = new List<string>();
                using (NpgsqlCommand intCmd = new NpgsqlCommand(
                    "SELECT i.name FROM OPPORTUNITY_INTEREST oi JOIN INTEREST i ON i.interest_id = oi.interest_id WHERE oi.opportunity_id = @id ORDER BY i.name",
                    conn))
                {
                    Db.AddParam(intCmd, "id", opportunityId);
                    using (NpgsqlDataReader r = intCmd.ExecuteReader())
                    {
                        while (r.Read())
                        {
                            interests.Add(r.GetString(0));
                        }
                    }
                }

                bool isSaved;
                using (NpgsqlCommand saveCmd = new NpgsqlCommand(
                    "SELECT 1 FROM SAVED_OPPORTUNITY WHERE student_id = @s AND opportunity_id = @o",
                    conn))
                {
                    Db.AddParam(saveCmd, "s", GetCurrentUserId());
                    Db.AddParam(saveCmd, "o", opportunityId);
                    isSaved = saveCmd.ExecuteScalar() != null;
                }

                List<string> failed = EligibilityService.GetFailedRequirements(conn, GetCurrentUserId(), opportunityId);
                List<string> requirements = EligibilityService.BuildRequirementsSummary(conn, opportunityId, genderReq, natReq);

                return Json(new
                {
                    opportunity_id = opportunityId,
                    title = title,
                    poster = posterName,
                    category = catName,
                    description = desc,
                    deadline = deadline.ToString("yyyy-MM-dd"),
                    status = status,
                    is_expired = deadline < Db.LocalToday(),
                    interests = interests,
                    requirements = requirements,
                    is_saved = isSaved,
                    eligible = failed.Count == 0,
                    failed_requirements = failed,
                    apply_path = "/opportunities/" + opportunityId + "/apply"
                });
            }
        }

        [HttpPost("/opportunities/{opportunityId:int}/save")]
        [ValidateAntiForgeryToken]
        public IActionResult ToggleSave(int opportunityId)
        {
            using (NpgsqlConnection conn = Db.OpenConnection(_config))
            {
                if (!AuthService.IsStudentOnboarded(conn, GetCurrentUserId()))
                {
                    return Forbid();
                }

                using (NpgsqlCommand checkCmd = new NpgsqlCommand("SELECT 1 FROM OPPORTUNITY WHERE opportunity_id = @id", conn))
                {
                    Db.AddParam(checkCmd, "id", opportunityId);
                    if (checkCmd.ExecuteScalar() == null)
                    {
                        return NotFound();
                    }
                }

                bool exists;
                using (NpgsqlCommand existsCmd = new NpgsqlCommand("SELECT 1 FROM SAVED_OPPORTUNITY WHERE student_id = @s AND opportunity_id = @o", conn))
                {
                    Db.AddParam(existsCmd, "s", GetCurrentUserId());
                    Db.AddParam(existsCmd, "o", opportunityId);
                    exists = existsCmd.ExecuteScalar() != null;
                }

                bool saved;
                if (exists)
                {
                    using (NpgsqlCommand delCmd = new NpgsqlCommand("DELETE FROM SAVED_OPPORTUNITY WHERE student_id = @s AND opportunity_id = @o", conn))
                    {
                        Db.AddParam(delCmd, "s", GetCurrentUserId());
                        Db.AddParam(delCmd, "o", opportunityId);
                        delCmd.ExecuteNonQuery();
                    }
                    saved = false;
                }
                else
                {
                    using (NpgsqlCommand insCmd = new NpgsqlCommand("INSERT INTO SAVED_OPPORTUNITY (student_id, opportunity_id) VALUES (@s, @o)", conn))
                    {
                        Db.AddParam(insCmd, "s", GetCurrentUserId());
                        Db.AddParam(insCmd, "o", opportunityId);
                        insCmd.ExecuteNonQuery();
                    }
                    saved = true;
                }

                return Json(new { saved = saved });
            }
        }

        [HttpGet("/opportunities/{opportunityId:int}/apply")]
        public IActionResult Apply(int opportunityId)
        {
            using (NpgsqlConnection conn = Db.OpenConnection(_config))
            {
                if (!AuthService.IsStudentOnboarded(conn, GetCurrentUserId()))
                {
                    return Redirect("/onboarding");
                }

                string appUrl = "";
                DateOnly deadline = default(DateOnly);
                string status = "";
                bool found = false;

                using (NpgsqlCommand cmd = new NpgsqlCommand("SELECT application_url, deadline, status FROM OPPORTUNITY WHERE opportunity_id = @id", conn))
                {
                    Db.AddParam(cmd, "id", opportunityId);
                    using (NpgsqlDataReader r = cmd.ExecuteReader())
                    {
                        if (r.Read())
                        {
                            found = true;
                            appUrl = r.GetString(0);
                            deadline = r.GetFieldValue<DateOnly>(1);
                            status = r.GetString(2);
                        }
                    }
                }

                if (!found)
                {
                    return NotFound();
                }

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

                List<string> failed = EligibilityService.GetFailedRequirements(conn, GetCurrentUserId(), opportunityId);
                if (failed.Count > 0)
                {
                    Response.StatusCode = 403;
                    ViewData["Reason"] = "You do not meet the eligibility requirements for this opportunity.";
                    ViewData["FailedRequirements"] = failed;
                    return View("Blocked");
                }

                using (NpgsqlCommand visitCmd = new NpgsqlCommand(
                    "INSERT INTO LINK_VISIT (visited_at, student_id, opportunity_id) VALUES (@dt, @s, @o)",
                    conn))
                {
                    Db.AddParam(visitCmd, "dt", Db.LocalNow());
                    Db.AddParam(visitCmd, "s", GetCurrentUserId());
                    Db.AddParam(visitCmd, "o", opportunityId);
                    visitCmd.ExecuteNonQuery();
                }

                return Redirect(appUrl);
            }
        }

        [HttpGet("/saved")]
        public IActionResult Saved()
        {
            using (NpgsqlConnection conn = Db.OpenConnection(_config))
            {
                if (!AuthService.IsStudentOnboarded(conn, GetCurrentUserId()))
                {
                    return Redirect("/onboarding");
                }

                DateOnly today = Db.LocalToday();
                List<OpportunityCardVm> list = new List<OpportunityCardVm>();

                string sql =
                    "SELECT " +
                    "o.opportunity_id, o.title, o.description, o.deadline, o.status, " +
                    "c.name AS category_name, " +
                    "COALESCE(p.org_name, 'Admin (' || u.username || ')') AS poster_name, " +
                    "EXISTS(SELECT 1 FROM HS_OPPORTUNITY hs WHERE hs.opportunity_id = o.opportunity_id) AS has_hs, " +
                    "EXISTS(SELECT 1 FROM UG_OPPORTUNITY ug WHERE ug.opportunity_id = o.opportunity_id) AS has_ug " +
                    "FROM SAVED_OPPORTUNITY s " +
                    "JOIN OPPORTUNITY o ON o.opportunity_id = s.opportunity_id " +
                    "JOIN CATEGORY c ON c.category_id = o.category_id " +
                    "JOIN APP_USER u ON u.user_id = o.posted_by " +
                    "LEFT JOIN PROVIDER p ON p.user_id = o.posted_by " +
                    "WHERE s.student_id = @sid " +
                    "ORDER BY (o.deadline < @today) ASC, o.deadline ASC, o.opportunity_id ASC";

                using (NpgsqlCommand cmd = new NpgsqlCommand(sql, conn))
                {
                    Db.AddParam(cmd, "sid", GetCurrentUserId());
                    Db.AddParam(cmd, "today", today);
                    using (NpgsqlDataReader r = cmd.ExecuteReader())
                    {
                        while (r.Read())
                        {
                            DateOnly dl = r.GetFieldValue<DateOnly>(3);
                            OpportunityCardVm card = new OpportunityCardVm();
                            card.OpportunityId = r.GetInt32(0);
                            card.Title = r.GetString(1);
                            card.Description = r.GetString(2);
                            card.Deadline = dl;
                            card.Status = r.GetString(4);
                            card.CategoryName = r.GetString(5);
                            card.PosterName = r.GetString(6);
                            card.LevelsLabel = EligibilityService.FormatLevelsLabel(r.GetBoolean(7), r.GetBoolean(8));
                            card.IsExpired = dl < today;
                            card.IsSaved = true;
                            list.Add(card);
                        }
                    }
                }

                ViewData["SavedCount"] = list.Count;
                return View(list);
            }
        }
    }
}
