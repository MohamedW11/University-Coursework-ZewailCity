using System;
using System.Collections.Generic;
using Npgsql;
using OpportunityAccess.Data;

namespace OpportunityAccess.Services
{
    public static class EligibilityService
    {
        private class HsOppRule
        {
            public int? MinGrade;
            public int? MaxGrade;
            public decimal? MinScore;
        }

        private class UgOppRule
        {
            public int? MinYear;
            public int? MaxYear;
            public decimal? MinGpa;
        }

        public static string FormatLevelsLabel(bool hasHs, bool hasUg)
        {
            if (hasHs && hasUg)
            {
                return "High school & Undergraduate";
            }
            if (hasHs)
            {
                return "High school";
            }
            if (hasUg)
            {
                return "Undergraduate";
            }
            return "";
        }

        public static List<string> GetFailedRequirements(NpgsqlConnection conn, int studentId, int opportunityId)
        {
            string? gender = null;
            string? nationality = null;
            string? level = null;

            using (NpgsqlCommand cmd = new NpgsqlCommand("SELECT gender, nationality, education_level FROM STUDENT WHERE user_id = @id", conn))
            {
                Db.AddParam(cmd, "id", studentId);
                using (NpgsqlDataReader r = cmd.ExecuteReader())
                {
                    if (!r.Read())
                    {
                        return new List<string> { "Student profile is incomplete." };
                    }
                    gender = r.IsDBNull(0) ? null : r.GetString(0);
                    nationality = r.IsDBNull(1) ? null : r.GetString(1);
                    level = r.GetString(2);
                }
            }

            string? genderReq = null;
            string? natReq = null;
            using (NpgsqlCommand cmd = new NpgsqlCommand("SELECT gender_requirement, nationality_requirement FROM OPPORTUNITY WHERE opportunity_id = @id", conn))
            {
                Db.AddParam(cmd, "id", opportunityId);
                using (NpgsqlDataReader r = cmd.ExecuteReader())
                {
                    if (!r.Read())
                    {
                        return new List<string> { "Opportunity not found." };
                    }
                    genderReq = r.IsDBNull(0) ? null : r.GetString(0);
                    natReq = r.IsDBNull(1) ? null : r.GetString(1);
                }
            }

            HsOppRule? hsOpp = ReadHsOpp(conn, opportunityId);
            UgOppRule? ugOpp = ReadUgOpp(conn, opportunityId);
            List<string> failed = new List<string>();

            if (level == "high_school" && hsOpp == null)
            {
                failed.Add("Not open to high school students.");
            }
            else if (level == "undergraduate" && ugOpp == null)
            {
                failed.Add("Not open to undergraduate students.");
            }

            if (!string.IsNullOrEmpty(genderReq) && gender != genderReq)
            {
                failed.Add("Gender must be " + genderReq + ".");
            }

            if (!string.IsNullOrEmpty(natReq) && nationality != natReq)
            {
                failed.Add("Nationality must be " + natReq + ".");
            }

            if (level == "high_school" && hsOpp != null)
            {
                int grade = 0;
                decimal score = 0;
                int trackId = 0;
                bool hasHs = false;

                using (NpgsqlCommand cmd = new NpgsqlCommand("SELECT grade_level, score_percent, track_id FROM HS_STUDENT WHERE user_id = @id", conn))
                {
                    Db.AddParam(cmd, "id", studentId);
                    using (NpgsqlDataReader r = cmd.ExecuteReader())
                    {
                        if (r.Read())
                        {
                            hasHs = true;
                            grade = r.GetInt32(0);
                            score = r.GetDecimal(1);
                            trackId = r.GetInt32(2);
                        }
                    }
                }

                if (!hasHs)
                {
                    failed.Add("High school profile details are missing.");
                }
                else
                {
                    if (hsOpp.MinGrade != null && grade < hsOpp.MinGrade.Value)
                    {
                        failed.Add("Minimum grade level is " + hsOpp.MinGrade.Value + ".");
                    }
                    if (hsOpp.MaxGrade != null && grade > hsOpp.MaxGrade.Value)
                    {
                        failed.Add("Maximum grade level is " + hsOpp.MaxGrade.Value + ".");
                    }
                    if (hsOpp.MinScore != null && score < hsOpp.MinScore.Value)
                    {
                        failed.Add("Minimum score is " + hsOpp.MinScore.Value.ToString("0.##") + "%.");
                    }

                    List<int> trackIds = new List<int>();
                    List<string> trackNames = new List<string>();
                    string sql = "SELECT t.track_id, t.name FROM HS_OPPORTUNITY_TRACK hot JOIN TRACK t ON t.track_id = hot.track_id WHERE hot.opportunity_id = @id ORDER BY t.name";
                    using (NpgsqlCommand cmd = new NpgsqlCommand(sql, conn))
                    {
                        Db.AddParam(cmd, "id", opportunityId);
                        using (NpgsqlDataReader r = cmd.ExecuteReader())
                        {
                            while (r.Read())
                            {
                                trackIds.Add(r.GetInt32(0));
                                trackNames.Add(r.GetString(1));
                            }
                        }
                    }
                    if (trackIds.Count > 0 && !trackIds.Contains(trackId))
                    {
                        failed.Add("Accepted tracks: " + string.Join(", ", trackNames) + ".");
                    }
                }
            }
            else if (level == "undergraduate" && ugOpp != null)
            {
                decimal gpa = 0;
                int? year = null;
                int majorId = 0;
                bool hasUg = false;

                using (NpgsqlCommand cmd = new NpgsqlCommand("SELECT gpa, year_of_study, major_id FROM UG_STUDENT WHERE user_id = @id", conn))
                {
                    Db.AddParam(cmd, "id", studentId);
                    using (NpgsqlDataReader r = cmd.ExecuteReader())
                    {
                        if (r.Read())
                        {
                            hasUg = true;
                            gpa = r.GetDecimal(0);
                            year = r.IsDBNull(1) ? null : r.GetInt32(1);
                            majorId = r.GetInt32(2);
                        }
                    }
                }

                if (!hasUg)
                {
                    failed.Add("Undergraduate profile details are missing.");
                }
                else
                {
                    if (ugOpp.MinYear != null && (year == null || year.Value < ugOpp.MinYear.Value))
                    {
                        failed.Add("Minimum year of study is " + ugOpp.MinYear.Value + ".");
                    }
                    if (ugOpp.MaxYear != null && (year == null || year.Value > ugOpp.MaxYear.Value))
                    {
                        failed.Add("Maximum year of study is " + ugOpp.MaxYear.Value + ".");
                    }
                    if (ugOpp.MinGpa != null && gpa < ugOpp.MinGpa.Value)
                    {
                        failed.Add("Minimum GPA is " + ugOpp.MinGpa.Value.ToString("0.00") + ".");
                    }

                    List<int> majorIds = new List<int>();
                    List<string> majorNames = new List<string>();
                    string sql = "SELECT m.major_id, m.name FROM UG_OPPORTUNITY_MAJOR uom JOIN MAJOR m ON m.major_id = uom.major_id WHERE uom.opportunity_id = @id ORDER BY m.name";
                    using (NpgsqlCommand cmd = new NpgsqlCommand(sql, conn))
                    {
                        Db.AddParam(cmd, "id", opportunityId);
                        using (NpgsqlDataReader r = cmd.ExecuteReader())
                        {
                            while (r.Read())
                            {
                                majorIds.Add(r.GetInt32(0));
                                majorNames.Add(r.GetString(1));
                            }
                        }
                    }
                    if (majorIds.Count > 0 && !majorIds.Contains(majorId))
                    {
                        failed.Add("Accepted majors: " + string.Join(", ", majorNames) + ".");
                    }
                }
            }

            return failed;
        }

        public static List<string> BuildRequirementsSummary(NpgsqlConnection conn, int opportunityId, string? genderReq, string? natReq)
        {
            HsOppRule? hsOpp = ReadHsOpp(conn, opportunityId);
            UgOppRule? ugOpp = ReadUgOpp(conn, opportunityId);
            List<string> reqs = new List<string>();

            string levels = FormatLevelsLabel(hsOpp != null, ugOpp != null);
            if (!string.IsNullOrEmpty(levels))
            {
                reqs.Add("Open to: " + levels);
            }
            if (!string.IsNullOrEmpty(genderReq))
            {
                reqs.Add("Gender: " + genderReq);
            }
            if (!string.IsNullOrEmpty(natReq))
            {
                reqs.Add("Nationality: " + natReq);
            }

            if (hsOpp != null)
            {
                List<string> parts = new List<string>();
                if (hsOpp.MinGrade != null || hsOpp.MaxGrade != null)
                {
                    int lo = hsOpp.MinGrade != null ? hsOpp.MinGrade.Value : 10;
                    int hi = hsOpp.MaxGrade != null ? hsOpp.MaxGrade.Value : 12;
                    parts.Add("grades " + lo + "-" + hi);
                }
                if (hsOpp.MinScore != null)
                {
                    parts.Add("min score " + hsOpp.MinScore.Value.ToString("0.##") + "%");
                }

                List<string> trackNames = new List<string>();
                string sql = "SELECT t.name FROM HS_OPPORTUNITY_TRACK hot JOIN TRACK t ON t.track_id = hot.track_id WHERE hot.opportunity_id = @id ORDER BY t.name";
                using (NpgsqlCommand cmd = new NpgsqlCommand(sql, conn))
                {
                    Db.AddParam(cmd, "id", opportunityId);
                    using (NpgsqlDataReader r = cmd.ExecuteReader())
                    {
                        while (r.Read())
                        {
                            trackNames.Add(r.GetString(0));
                        }
                    }
                }
                if (trackNames.Count > 0)
                {
                    parts.Add("tracks: " + string.Join(", ", trackNames));
                }
                if (parts.Count > 0)
                {
                    reqs.Add("High school: " + string.Join("; ", parts));
                }
            }

            if (ugOpp != null)
            {
                List<string> parts = new List<string>();
                if (ugOpp.MinYear != null || ugOpp.MaxYear != null)
                {
                    int lo = ugOpp.MinYear != null ? ugOpp.MinYear.Value : 1;
                    int hi = ugOpp.MaxYear != null ? ugOpp.MaxYear.Value : 5;
                    parts.Add("years " + lo + "-" + hi);
                }
                if (ugOpp.MinGpa != null)
                {
                    parts.Add("min GPA " + ugOpp.MinGpa.Value.ToString("0.00"));
                }

                List<string> majorNames = new List<string>();
                string sql = "SELECT m.name FROM UG_OPPORTUNITY_MAJOR uom JOIN MAJOR m ON m.major_id = uom.major_id WHERE uom.opportunity_id = @id ORDER BY m.name";
                using (NpgsqlCommand cmd = new NpgsqlCommand(sql, conn))
                {
                    Db.AddParam(cmd, "id", opportunityId);
                    using (NpgsqlDataReader r = cmd.ExecuteReader())
                    {
                        while (r.Read())
                        {
                            majorNames.Add(r.GetString(0));
                        }
                    }
                }
                if (majorNames.Count > 0)
                {
                    parts.Add("majors: " + string.Join(", ", majorNames));
                }
                if (parts.Count > 0)
                {
                    reqs.Add("Undergraduate: " + string.Join("; ", parts));
                }
            }

            return reqs;
        }

        private static HsOppRule? ReadHsOpp(NpgsqlConnection conn, int oppId)
        {
            using (NpgsqlCommand cmd = new NpgsqlCommand("SELECT min_grade_level, max_grade_level, min_score_percent FROM HS_OPPORTUNITY WHERE opportunity_id = @id", conn))
            {
                Db.AddParam(cmd, "id", oppId);
                using (NpgsqlDataReader r = cmd.ExecuteReader())
                {
                    if (!r.Read())
                    {
                        return null;
                    }
                    HsOppRule rule = new HsOppRule();
                    rule.MinGrade = r.IsDBNull(0) ? null : r.GetInt32(0);
                    rule.MaxGrade = r.IsDBNull(1) ? null : r.GetInt32(1);
                    rule.MinScore = r.IsDBNull(2) ? null : r.GetDecimal(2);
                    return rule;
                }
            }
        }

        private static UgOppRule? ReadUgOpp(NpgsqlConnection conn, int oppId)
        {
            using (NpgsqlCommand cmd = new NpgsqlCommand("SELECT min_year, max_year, min_gpa FROM UG_OPPORTUNITY WHERE opportunity_id = @id", conn))
            {
                Db.AddParam(cmd, "id", oppId);
                using (NpgsqlDataReader r = cmd.ExecuteReader())
                {
                    if (!r.Read())
                    {
                        return null;
                    }
                    UgOppRule rule = new UgOppRule();
                    rule.MinYear = r.IsDBNull(0) ? null : r.GetInt32(0);
                    rule.MaxYear = r.IsDBNull(1) ? null : r.GetInt32(1);
                    rule.MinGpa = r.IsDBNull(2) ? null : r.GetDecimal(2);
                    return rule;
                }
            }
        }
    }
}
