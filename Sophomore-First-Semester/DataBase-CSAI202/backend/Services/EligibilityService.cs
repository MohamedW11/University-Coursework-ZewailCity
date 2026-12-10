using Npgsql;
using OpportunityAccess.Data;

namespace OpportunityAccess.Services;

public static class EligibilityService
{
    public static string FormatLevelsLabel(bool hasHs, bool hasUg)
    {
        if (hasHs && hasUg) return "High school & Undergraduate";
        if (hasHs) return "High school";
        if (hasUg) return "Undergraduate";
        return "";
    }

    public static List<string> GetFailedRequirements(NpgsqlConnection conn, int studentId, int opportunityId)
    {
        string? gender = null;
        string? nationality = null;
        string? level = null;

        using (var cmd = Db.CreateCommand(conn, "SELECT gender, nationality, education_level FROM STUDENT WHERE user_id = @id", null, ("id", studentId)))
        using (var r = cmd.ExecuteReader())
        {
            if (!r.Read()) return new List<string> { "Student profile is incomplete." };
            gender = r.IsDBNull(0) ? null : r.GetString(0);
            nationality = r.IsDBNull(1) ? null : r.GetString(1);
            level = r.GetString(2);
        }

        string? genderReq = null;
        string? natReq = null;
        using (var cmd = Db.CreateCommand(conn, "SELECT gender_requirement, nationality_requirement FROM OPPORTUNITY WHERE opportunity_id = @id", null, ("id", opportunityId)))
        using (var r = cmd.ExecuteReader())
        {
            if (!r.Read()) return new List<string> { "Opportunity not found." };
            genderReq = r.IsDBNull(0) ? null : r.GetString(0);
            natReq = r.IsDBNull(1) ? null : r.GetString(1);
        }

        var hsOpp = ReadHsOpp(conn, opportunityId);
        var ugOpp = ReadUgOpp(conn, opportunityId);
        var failed = new List<string>();

        if (level == "high_school" && hsOpp is null)
            failed.Add("Not open to high school students.");
        else if (level == "undergraduate" && ugOpp is null)
            failed.Add("Not open to undergraduate students.");

        if (!string.IsNullOrEmpty(genderReq) && gender != genderReq)
            failed.Add($"Gender must be {genderReq}.");

        if (!string.IsNullOrEmpty(natReq) && nationality != natReq)
            failed.Add($"Nationality must be {natReq}.");

        if (level == "high_school" && hsOpp is not null)
        {
            int grade = 0;
            decimal score = 0;
            int trackId = 0;
            bool hasHs = false;

            using (var cmd = Db.CreateCommand(conn, "SELECT grade_level, score_percent, track_id FROM HS_STUDENT WHERE user_id = @id", null, ("id", studentId)))
            using (var r = cmd.ExecuteReader())
            {
                if (r.Read())
                {
                    hasHs = true;
                    grade = r.GetInt32(0);
                    score = r.GetDecimal(1);
                    trackId = r.GetInt32(2);
                }
            }

            if (!hasHs)
            {
                failed.Add("High school profile details are missing.");
            }
            else
            {
                if (hsOpp.Value.MinGrade is not null && grade < hsOpp.Value.MinGrade.Value)
                    failed.Add($"Minimum grade level is {hsOpp.Value.MinGrade.Value}.");
                if (hsOpp.Value.MaxGrade is not null && grade > hsOpp.Value.MaxGrade.Value)
                    failed.Add($"Maximum grade level is {hsOpp.Value.MaxGrade.Value}.");
                if (hsOpp.Value.MinScore is not null && score < hsOpp.Value.MinScore.Value)
                    failed.Add($"Minimum score is {hsOpp.Value.MinScore.Value:0.##}%.");

                var trackIds = new List<int>();
                var trackNames = new List<string>();
                using (var cmd = Db.CreateCommand(conn,
                    "SELECT t.track_id, t.name FROM HS_OPPORTUNITY_TRACK hot JOIN TRACK t ON t.track_id = hot.track_id WHERE hot.opportunity_id = @id ORDER BY t.name",
                    null, ("id", opportunityId)))
                using (var r = cmd.ExecuteReader())
                {
                    while (r.Read())
                    {
                        trackIds.Add(r.GetInt32(0));
                        trackNames.Add(r.GetString(1));
                    }
                }
                if (trackIds.Count > 0 && !trackIds.Contains(trackId))
                    failed.Add("Accepted tracks: " + string.Join(", ", trackNames) + ".");
            }
        }
        else if (level == "undergraduate" && ugOpp is not null)
        {
            decimal gpa = 0;
            int? year = null;
            int majorId = 0;
            bool hasUg = false;

            using (var cmd = Db.CreateCommand(conn, "SELECT gpa, year_of_study, major_id FROM UG_STUDENT WHERE user_id = @id", null, ("id", studentId)))
            using (var r = cmd.ExecuteReader())
            {
                if (r.Read())
                {
                    hasUg = true;
                    gpa = r.GetDecimal(0);
                    year = r.IsDBNull(1) ? null : r.GetInt32(1);
                    majorId = r.GetInt32(2);
                }
            }

            if (!hasUg)
            {
                failed.Add("Undergraduate profile details are missing.");
            }
            else
            {
                if (ugOpp.Value.MinYear is not null && (year is null || year.Value < ugOpp.Value.MinYear.Value))
                    failed.Add($"Minimum year of study is {ugOpp.Value.MinYear.Value}.");
                if (ugOpp.Value.MaxYear is not null && (year is null || year.Value > ugOpp.Value.MaxYear.Value))
                    failed.Add($"Maximum year of study is {ugOpp.Value.MaxYear.Value}.");
                if (ugOpp.Value.MinGpa is not null && gpa < ugOpp.Value.MinGpa.Value)
                    failed.Add($"Minimum GPA is {ugOpp.Value.MinGpa.Value:0.00}.");

                var majorIds = new List<int>();
                var majorNames = new List<string>();
                using (var cmd = Db.CreateCommand(conn,
                    "SELECT m.major_id, m.name FROM UG_OPPORTUNITY_MAJOR uom JOIN MAJOR m ON m.major_id = uom.major_id WHERE uom.opportunity_id = @id ORDER BY m.name",
                    null, ("id", opportunityId)))
                using (var r = cmd.ExecuteReader())
                {
                    while (r.Read())
                    {
                        majorIds.Add(r.GetInt32(0));
                        majorNames.Add(r.GetString(1));
                    }
                }
                if (majorIds.Count > 0 && !majorIds.Contains(majorId))
                    failed.Add("Accepted majors: " + string.Join(", ", majorNames) + ".");
            }
        }

        return failed;
    }

    public static List<string> BuildRequirementsSummary(NpgsqlConnection conn, int opportunityId, string? genderReq, string? natReq)
    {
        var hsOpp = ReadHsOpp(conn, opportunityId);
        var ugOpp = ReadUgOpp(conn, opportunityId);
        var reqs = new List<string>();

        var levels = FormatLevelsLabel(hsOpp is not null, ugOpp is not null);
        if (!string.IsNullOrEmpty(levels)) reqs.Add($"Open to: {levels}");
        if (!string.IsNullOrEmpty(genderReq)) reqs.Add($"Gender: {genderReq}");
        if (!string.IsNullOrEmpty(natReq)) reqs.Add($"Nationality: {natReq}");

        if (hsOpp is not null)
        {
            var parts = new List<string>();
            if (hsOpp.Value.MinGrade is not null || hsOpp.Value.MaxGrade is not null)
                parts.Add($"grades {hsOpp.Value.MinGrade ?? 10}-{hsOpp.Value.MaxGrade ?? 12}");
            if (hsOpp.Value.MinScore is not null)
                parts.Add($"min score {hsOpp.Value.MinScore.Value:0.##}%");

            var trackNames = new List<string>();
            using (var cmd = Db.CreateCommand(conn,
                "SELECT t.name FROM HS_OPPORTUNITY_TRACK hot JOIN TRACK t ON t.track_id = hot.track_id WHERE hot.opportunity_id = @id ORDER BY t.name",
                null, ("id", opportunityId)))
            using (var r = cmd.ExecuteReader())
            {
                while (r.Read()) trackNames.Add(r.GetString(0));
            }
            if (trackNames.Count > 0) parts.Add("tracks: " + string.Join(", ", trackNames));
            if (parts.Count > 0) reqs.Add("High school: " + string.Join("; ", parts));
        }

        if (ugOpp is not null)
        {
            var parts = new List<string>();
            if (ugOpp.Value.MinYear is not null || ugOpp.Value.MaxYear is not null)
                parts.Add($"years {ugOpp.Value.MinYear ?? 1}-{ugOpp.Value.MaxYear ?? 5}");
            if (ugOpp.Value.MinGpa is not null)
                parts.Add($"min GPA {ugOpp.Value.MinGpa.Value:0.00}");

            var majorNames = new List<string>();
            using (var cmd = Db.CreateCommand(conn,
                "SELECT m.name FROM UG_OPPORTUNITY_MAJOR uom JOIN MAJOR m ON m.major_id = uom.major_id WHERE uom.opportunity_id = @id ORDER BY m.name",
                null, ("id", opportunityId)))
            using (var r = cmd.ExecuteReader())
            {
                while (r.Read()) majorNames.Add(r.GetString(0));
            }
            if (majorNames.Count > 0) parts.Add("majors: " + string.Join(", ", majorNames));
            if (parts.Count > 0) reqs.Add("Undergraduate: " + string.Join("; ", parts));
        }

        return reqs;
    }

    private static (int? MinGrade, int? MaxGrade, decimal? MinScore)? ReadHsOpp(NpgsqlConnection conn, int oppId)
    {
        using var cmd = Db.CreateCommand(conn, "SELECT min_grade_level, max_grade_level, min_score_percent FROM HS_OPPORTUNITY WHERE opportunity_id = @id", null, ("id", oppId));
        using var r = cmd.ExecuteReader();
        if (!r.Read()) return null;
        return (
            r.IsDBNull(0) ? null : r.GetInt32(0),
            r.IsDBNull(1) ? null : r.GetInt32(1),
            r.IsDBNull(2) ? null : r.GetDecimal(2)
        );
    }

    private static (int? MinYear, int? MaxYear, decimal? MinGpa)? ReadUgOpp(NpgsqlConnection conn, int oppId)
    {
        using var cmd = Db.CreateCommand(conn, "SELECT min_year, max_year, min_gpa FROM UG_OPPORTUNITY WHERE opportunity_id = @id", null, ("id", oppId));
        using var r = cmd.ExecuteReader();
        if (!r.Read()) return null;
        return (
            r.IsDBNull(0) ? null : r.GetInt32(0),
            r.IsDBNull(1) ? null : r.GetInt32(1),
            r.IsDBNull(2) ? null : r.GetDecimal(2)
        );
    }
}
