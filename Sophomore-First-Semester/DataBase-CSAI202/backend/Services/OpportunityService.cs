using Npgsql;
using OpportunityAccess.Data;
using OpportunityAccess.Models;

namespace OpportunityAccess.Services;

public static class OpportunityService
{
    public static List<LookupItem> GetLookup(NpgsqlConnection conn, string table, string idCol)
    {
        var items = new List<LookupItem>();
        using var cmd = Db.CreateCommand(conn, $"SELECT {idCol}, name FROM {table} ORDER BY name");
        using var r = cmd.ExecuteReader();
        while (r.Read())
            items.Add(new LookupItem(r.GetInt32(0), r.GetString(1)));
        return items;
    }

    public static List<int>? ParseUniqueInts(IEnumerable<string> rawValues)
    {
        var ids = new List<int>();
        foreach (var raw in rawValues)
        {
            if (!int.TryParse(raw, out var num)) return null;
            if (!ids.Contains(num)) ids.Add(num);
        }
        return ids;
    }

    public static (List<int>? Ids, string? Error) ValidateIdList(NpgsqlConnection conn, IEnumerable<string> rawValues, string table, string idCol, string label)
    {
        var rawList = rawValues.ToList();
        if (rawList.Count == 0) return (new List<int>(), null);

        var ids = ParseUniqueInts(rawList);
        if (ids is null) return (null, $"Invalid {label} selection.");

        using var cmd = Db.CreateCommand(conn, $"SELECT COUNT(*) FROM {table} WHERE {idCol} = ANY(@ids)", null, ("ids", ids.ToArray()));
        var found = Convert.ToInt32(cmd.ExecuteScalar());
        if (found != ids.Count) return (null, $"One or more selected {label} are invalid.");
        return (ids, null);
    }

    public static OpportunityFormVm BuildFormVm(NpgsqlConnection conn, string formAction, bool includeFormTypeField, OpportunityFormVm? existing = null)
    {
        var vm = existing ?? new OpportunityFormVm();
        vm.Categories = GetLookup(conn, "CATEGORY", "category_id");
        vm.Interests = GetLookup(conn, "INTEREST", "interest_id");
        vm.Tracks = GetLookup(conn, "TRACK", "track_id");
        vm.Majors = GetLookup(conn, "MAJOR", "major_id");
        vm.TodayStr = Db.LocalToday().ToString("yyyy-MM-dd");
        vm.FormAction = formAction;
        vm.IncludeFormTypeField = includeFormTypeField;
        return vm;
    }

    public static List<OpportunityCardVm> GetRecommended(NpgsqlConnection conn, int studentId, HashSet<int> savedIds)
    {
        var today = Db.LocalToday();
        var candidates = new List<OpportunityCardVm>();

        using (var cmd = Db.CreateCommand(conn, """
            SELECT
                o.opportunity_id,
                o.title,
                o.description,
                o.deadline,
                c.name AS category_name,
                COALESCE(p.org_name, 'Admin (' || u.username || ')') AS poster_name,
                COUNT(DISTINCT si.interest_id) AS shared_interests
            FROM OPPORTUNITY o
            JOIN CATEGORY c ON c.category_id = o.category_id
            JOIN APP_USER u ON u.user_id = o.posted_by
            LEFT JOIN PROVIDER p ON p.user_id = o.posted_by
            JOIN OPPORTUNITY_INTEREST oi ON oi.opportunity_id = o.opportunity_id
            JOIN STUDENT_INTEREST si ON si.interest_id = oi.interest_id AND si.student_id = @sid
            WHERE o.status = 'active'
              AND o.deadline >= @today
            GROUP BY o.opportunity_id, o.title, o.description, o.deadline, c.name, poster_name
            ORDER BY o.deadline ASC, shared_interests DESC, o.opportunity_id ASC
            """, null, ("sid", studentId), ("today", today)))
        using (var r = cmd.ExecuteReader())
        {
            while (r.Read())
            {
                var oppId = r.GetInt32(0);
                candidates.Add(new OpportunityCardVm
                {
                    OpportunityId = oppId,
                    Title = r.GetString(1),
                    Description = r.GetString(2),
                    Deadline = r.GetFieldValue<DateOnly>(3),
                    CategoryName = r.GetString(4),
                    PosterName = r.GetString(5),
                    SharedInterests = Convert.ToInt32(r.GetInt64(6)),
                    IsSaved = savedIds.Contains(oppId),
                });
            }
        }

        var recommended = new List<OpportunityCardVm>();
        foreach (var item in candidates)
        {
            if (EligibilityService.GetFailedRequirements(conn, studentId, item.OpportunityId).Count == 0)
            {
                recommended.Add(item);
                if (recommended.Count == 6) break;
            }
        }
        return recommended;
    }

    public static List<OpportunityCardVm> GetAllActive(NpgsqlConnection conn, string q, HashSet<int> savedIds)
    {
        var today = Db.LocalToday();
        var sql = """
            SELECT
                o.opportunity_id,
                o.title,
                o.description,
                o.deadline,
                c.name AS category_name,
                COALESCE(p.org_name, 'Admin (' || u.username || ')') AS poster_name,
                EXISTS(SELECT 1 FROM HS_OPPORTUNITY hs WHERE hs.opportunity_id = o.opportunity_id) AS has_hs,
                EXISTS(SELECT 1 FROM UG_OPPORTUNITY ug WHERE ug.opportunity_id = o.opportunity_id) AS has_ug
            FROM OPPORTUNITY o
            JOIN CATEGORY c ON c.category_id = o.category_id
            JOIN APP_USER u ON u.user_id = o.posted_by
            LEFT JOIN PROVIDER p ON p.user_id = o.posted_by
            WHERE o.status = 'active'
              AND o.deadline >= @today
            """;

        var parameters = new List<(string, object?)> { ("today", today) };
        if (!string.IsNullOrEmpty(q))
        {
            sql += " AND (LOWER(o.title) LIKE @pat OR LOWER(o.description) LIKE @pat)";
            parameters.Add(("pat", $"%{q.ToLowerInvariant()}%"));
        }
        sql += " ORDER BY o.deadline ASC, o.opportunity_id ASC";

        var list = new List<OpportunityCardVm>();
        using var cmd = Db.CreateCommand(conn, sql, null, parameters.ToArray());
        using var r = cmd.ExecuteReader();
        while (r.Read())
        {
            var oppId = r.GetInt32(0);
            list.Add(new OpportunityCardVm
            {
                OpportunityId = oppId,
                Title = r.GetString(1),
                Description = r.GetString(2),
                Deadline = r.GetFieldValue<DateOnly>(3),
                CategoryName = r.GetString(4),
                PosterName = r.GetString(5),
                LevelsLabel = EligibilityService.FormatLevelsLabel(r.GetBoolean(6), r.GetBoolean(7)),
                IsSaved = savedIds.Contains(oppId),
            });
        }
        return list;
    }

    public static (bool Ok, string? Error, OpportunityFormVm FormVm) CreateFromForm(NpgsqlConnection conn, int postedBy, IFormCollection form)
    {
        var vm = new OpportunityFormVm
        {
            Title = (form["title"].ToString() ?? "").Trim(),
            Description = (form["description"].ToString() ?? "").Trim(),
            Deadline = (form["deadline"].ToString() ?? "").Trim(),
            ApplicationUrl = (form["application_url"].ToString() ?? "").Trim(),
            CategoryId = (form["category_id"].ToString() ?? "").Trim(),
            GenderRequirement = (form["gender_requirement"].ToString() ?? "").Trim(),
            NationalityRequirement = (form["nationality_requirement"].ToString() ?? "").Trim(),
            InterestIds = form["interest_ids"].Where(x => x != null).Cast<string>().ToList(),
            TargetLevels = form["target_levels"].Where(x => x != null).Cast<string>().ToList(),
            MinGradeLevel = (form["min_grade_level"].ToString() ?? "").Trim(),
            MaxGradeLevel = (form["max_grade_level"].ToString() ?? "").Trim(),
            MinScorePercent = (form["min_score_percent"].ToString() ?? "").Trim(),
            TrackIds = form["track_ids"].Where(x => x != null).Cast<string>().ToList(),
            MinYear = (form["min_year"].ToString() ?? "").Trim(),
            MaxYear = (form["max_year"].ToString() ?? "").Trim(),
            MinGpa = (form["min_gpa"].ToString() ?? "").Trim(),
            MajorIds = form["major_ids"].Where(x => x != null).Cast<string>().ToList(),
        };

        if (string.IsNullOrEmpty(vm.Title) || vm.Title.Length > 150)
            return (false, "Title is required (max 150 characters).", vm);
        if (string.IsNullOrEmpty(vm.Description))
            return (false, "Description is required.", vm);

        if (!DateOnly.TryParseExact(vm.Deadline, "yyyy-MM-dd", out var deadlineDate))
            return (false, "Please enter a valid deadline date.", vm);
        if (deadlineDate < Db.LocalToday())
            return (false, "Deadline must be today or later.", vm);

        var url = vm.ApplicationUrl;
        var hasScheme = url.StartsWith("http://", StringComparison.Ordinal) || url.StartsWith("https://", StringComparison.Ordinal);
        if (string.IsNullOrEmpty(url) || url.Length > 500 || url.Contains(' ') || !hasScheme || url.Split("://", 2)[1].Length == 0)
            return (false, "Application link must be a valid http:// or https:// URL.", vm);

        if (!int.TryParse(vm.CategoryId, out var categoryId))
            return (false, "Please select a valid category.", vm);
        using (var catCmd = Db.CreateCommand(conn, "SELECT 1 FROM CATEGORY WHERE category_id = @id", null, ("id", categoryId)))
        {
            if (catCmd.ExecuteScalar() is null) return (false, "Selected category is invalid.", vm);
        }

        string? genderReq = string.IsNullOrEmpty(vm.GenderRequirement) ? null : vm.GenderRequirement;
        if (genderReq is not null && !AuthService.Genders.Contains(genderReq))
            return (false, "Selected gender requirement is invalid.", vm);

        string? natReq = string.IsNullOrEmpty(vm.NationalityRequirement) ? null : vm.NationalityRequirement;
        if (natReq is not null && !AuthService.OpportunityNationalities.Contains(natReq))
            return (false, "Selected nationality requirement is invalid.", vm);

        var (interestIds, intErr) = ValidateIdList(conn, vm.InterestIds, "INTEREST", "interest_id", "interests");
        if (intErr is not null) return (false, intErr, vm);
        if (interestIds is null || interestIds.Count == 0)
            return (false, "Select at least one interest.", vm);

        var levels = vm.TargetLevels.Where(l => l is "high_school" or "undergraduate").Distinct().ToList();
        if (levels.Count == 0 || vm.TargetLevels.Any(l => l is not ("high_school" or "undergraduate")))
            return (false, "Select High school, Undergraduate, or both.", vm);

        int? minG = null, maxG = null;
        decimal? minS = null;
        var trackIds = new List<int>();
        if (levels.Contains("high_school"))
        {
            string? err;
            (minG, err) = ParseOptionalInt(vm.MinGradeLevel, "Min grade", 10, 12);
            if (err is not null) return (false, err, vm);
            (maxG, err) = ParseOptionalInt(vm.MaxGradeLevel, "Max grade", 10, 12);
            if (err is not null) return (false, err, vm);
            if (minG is not null && maxG is not null && minG > maxG)
                return (false, "High school min grade cannot exceed max grade.", vm);
            (minS, err) = ParseOptionalDecimal(vm.MinScorePercent, "Min score %", 0m, 100m);
            if (err is not null) return (false, err, vm);
            var (tIds, tErr) = ValidateIdList(conn, vm.TrackIds, "TRACK", "track_id", "tracks");
            if (tErr is not null) return (false, tErr, vm);
            trackIds = tIds!;
        }

        int? minY = null, maxY = null;
        decimal? minGpa = null;
        var majorIds = new List<int>();
        if (levels.Contains("undergraduate"))
        {
            string? err;
            (minY, err) = ParseOptionalInt(vm.MinYear, "Min year", 1, 5);
            if (err is not null) return (false, err, vm);
            (maxY, err) = ParseOptionalInt(vm.MaxYear, "Max year", 1, 5);
            if (err is not null) return (false, err, vm);
            if (minY is not null && maxY is not null && minY > maxY)
                return (false, "Undergraduate min year cannot exceed max year.", vm);
            (minGpa, err) = ParseOptionalDecimal(vm.MinGpa, "Min GPA", 0m, 4m);
            if (err is not null) return (false, err, vm);
            var (mIds, mErr) = ValidateIdList(conn, vm.MajorIds, "MAJOR", "major_id", "majors");
            if (mErr is not null) return (false, mErr, vm);
            majorIds = mIds!;
        }

        using var tx = conn.BeginTransaction();
        try
        {
            int oppId;
            using (var cmd = Db.CreateCommand(conn, """
                INSERT INTO OPPORTUNITY (
                    title, description, deadline, application_url, status,
                    gender_requirement, nationality_requirement, posted_by, category_id
                )
                VALUES (@t, @d, @dl, @u, 'active', @g, @n, @p, @c)
                RETURNING opportunity_id
                """, tx,
                ("t", vm.Title), ("d", vm.Description), ("dl", deadlineDate), ("u", url),
                ("g", genderReq), ("n", natReq), ("p", postedBy), ("c", categoryId)))
            {
                oppId = Convert.ToInt32(cmd.ExecuteScalar());
            }

            foreach (var iid in interestIds)
            {
                using var cmd = Db.CreateCommand(conn, "INSERT INTO OPPORTUNITY_INTEREST (opportunity_id, interest_id) VALUES (@o, @i)", tx, ("o", oppId), ("i", iid));
                cmd.ExecuteNonQuery();
            }

            if (levels.Contains("high_school"))
            {
                using (var cmd = Db.CreateCommand(conn,
                    "INSERT INTO HS_OPPORTUNITY (opportunity_id, min_grade_level, max_grade_level, min_score_percent) VALUES (@o, @minG, @maxG, @minS)",
                    tx, ("o", oppId), ("minG", minG), ("maxG", maxG), ("minS", minS)))
                {
                    cmd.ExecuteNonQuery();
                }
                foreach (var tid in trackIds)
                {
                    using var cmd = Db.CreateCommand(conn, "INSERT INTO HS_OPPORTUNITY_TRACK (opportunity_id, track_id) VALUES (@o, @t)", tx, ("o", oppId), ("t", tid));
                    cmd.ExecuteNonQuery();
                }
            }

            if (levels.Contains("undergraduate"))
            {
                using (var cmd = Db.CreateCommand(conn,
                    "INSERT INTO UG_OPPORTUNITY (opportunity_id, min_year, max_year, min_gpa) VALUES (@o, @minY, @maxY, @minGpa)",
                    tx, ("o", oppId), ("minY", minY), ("maxY", maxY), ("minGpa", minGpa)))
                {
                    cmd.ExecuteNonQuery();
                }
                foreach (var mid in majorIds)
                {
                    using var cmd = Db.CreateCommand(conn, "INSERT INTO UG_OPPORTUNITY_MAJOR (opportunity_id, major_id) VALUES (@o, @m)", tx, ("o", oppId), ("m", mid));
                    cmd.ExecuteNonQuery();
                }
            }

            tx.Commit();
            return (true, null, new OpportunityFormVm());
        }
        catch (PostgresException)
        {
            tx.Rollback();
            return (false, "Could not publish opportunity due to a database constraint.", vm);
        }
    }

    private static (int? Val, string? Error) ParseOptionalInt(string raw, string label, int lo, int hi)
    {
        if (string.IsNullOrEmpty(raw)) return (null, null);
        if (!int.TryParse(raw, out var val)) return (null, $"{label} must be an integer.");
        if (val < lo || val > hi) return (null, $"{label} must be between {lo} and {hi}.");
        return (val, null);
    }

    private static (decimal? Val, string? Error) ParseOptionalDecimal(string raw, string label, decimal lo, decimal hi)
    {
        if (string.IsNullOrEmpty(raw)) return (null, null);
        if (!decimal.TryParse(raw, out var val)) return (null, $"{label} must be a number.");
        val = Math.Round(val, 2);
        if (val < lo || val > hi) return (null, $"{label} must be between {lo} and {hi}.");
        return (val, null);
    }
}
