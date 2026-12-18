using System;
using System.Collections.Generic;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Primitives;
using Npgsql;
using OpportunityAccess.Data;
using OpportunityAccess.Models;

namespace OpportunityAccess.Services
{
    public static class OpportunityService
    {
        public static List<string> ReadFormList(IFormCollection form, string key)
        {
            List<string> list = new List<string>();
            StringValues values = form[key];
            foreach (string? val in values)
            {
                if (val != null)
                {
                    list.Add(val);
                }
            }
            return list;
        }

        public static bool ContainsString(string[] arr, string value)
        {
            foreach (string item in arr)
            {
                if (item == value)
                {
                    return true;
                }
            }
            return false;
        }

        public static List<LookupItem> GetLookup(NpgsqlConnection conn, string table, string idCol)
        {
            List<LookupItem> items = new List<LookupItem>();
            string sql = "SELECT " + idCol + ", name FROM " + table + " ORDER BY name";
            using (NpgsqlCommand cmd = new NpgsqlCommand(sql, conn))
            using (NpgsqlDataReader r = cmd.ExecuteReader())
            {
                while (r.Read())
                {
                    items.Add(new LookupItem(r.GetInt32(0), r.GetString(1)));
                }
            }
            return items;
        }

        public static List<int>? ParseUniqueInts(List<string> rawValues)
        {
            List<int> ids = new List<int>();
            foreach (string raw in rawValues)
            {
                int num;
                if (!int.TryParse(raw, out num))
                {
                    return null;
                }
                if (!ids.Contains(num))
                {
                    ids.Add(num);
                }
            }
            return ids;
        }

        public static IdValidationResult ValidateIdList(NpgsqlConnection conn, List<string> rawValues, string table, string idCol, string label)
        {
            IdValidationResult result = new IdValidationResult();
            if (rawValues.Count == 0)
            {
                result.Ids = new List<int>();
                return result;
            }

            List<int>? ids = ParseUniqueInts(rawValues);
            if (ids == null)
            {
                result.Error = "Invalid " + label + " selection.";
                return result;
            }

            List<string> paramNames = new List<string>();
            for (int i = 0; i < ids.Count; i++)
            {
                paramNames.Add("@id" + i);
            }
            string sql = "SELECT COUNT(*) FROM " + table + " WHERE " + idCol + " IN (" + string.Join(", ", paramNames) + ")";

            using (NpgsqlCommand cmd = new NpgsqlCommand(sql, conn))
            {
                for (int i = 0; i < ids.Count; i++)
                {
                    Db.AddParam(cmd, "id" + i, ids[i]);
                }
                int found = Convert.ToInt32(cmd.ExecuteScalar());
                if (found != ids.Count)
                {
                    result.Error = "One or more selected " + label + " are invalid.";
                    return result;
                }
            }

            result.Ids = ids;
            return result;
        }

        public static OpportunityFormVm BuildFormVm(NpgsqlConnection conn, string formAction, bool includeFormTypeField, OpportunityFormVm? existing = null)
        {
            OpportunityFormVm vm = existing != null ? existing : new OpportunityFormVm();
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
            DateOnly today = Db.LocalToday();
            List<OpportunityCardVm> candidates = new List<OpportunityCardVm>();

            string sql = @"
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
                ORDER BY o.deadline ASC, shared_interests DESC, o.opportunity_id ASC";

            using (NpgsqlCommand cmd = new NpgsqlCommand(sql, conn))
            {
                Db.AddParam(cmd, "sid", studentId);
                Db.AddParam(cmd, "today", today);
                using (NpgsqlDataReader r = cmd.ExecuteReader())
                {
                    while (r.Read())
                    {
                        int oppId = r.GetInt32(0);
                        OpportunityCardVm card = new OpportunityCardVm();
                        card.OpportunityId = oppId;
                        card.Title = r.GetString(1);
                        card.Description = r.GetString(2);
                        card.Deadline = r.GetFieldValue<DateOnly>(3);
                        card.CategoryName = r.GetString(4);
                        card.PosterName = r.GetString(5);
                        card.SharedInterests = Convert.ToInt32(r.GetInt64(6));
                        card.IsSaved = savedIds.Contains(oppId);
                        candidates.Add(card);
                    }
                }
            }

            List<OpportunityCardVm> recommended = new List<OpportunityCardVm>();
            foreach (OpportunityCardVm item in candidates)
            {
                if (EligibilityService.GetFailedRequirements(conn, studentId, item.OpportunityId).Count == 0)
                {
                    recommended.Add(item);
                    if (recommended.Count == 6)
                    {
                        break;
                    }
                }
            }
            return recommended;
        }

        public static List<OpportunityCardVm> GetAllActive(NpgsqlConnection conn, string q, HashSet<int> savedIds)
        {
            DateOnly today = Db.LocalToday();
            string sql = @"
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
                  AND o.deadline >= @today";

            if (!string.IsNullOrEmpty(q))
            {
                sql += " AND (LOWER(o.title) LIKE @pat OR LOWER(o.description) LIKE @pat)";
            }
            sql += " ORDER BY o.deadline ASC, o.opportunity_id ASC";

            List<OpportunityCardVm> list = new List<OpportunityCardVm>();
            using (NpgsqlCommand cmd = new NpgsqlCommand(sql, conn))
            {
                Db.AddParam(cmd, "today", today);
                if (!string.IsNullOrEmpty(q))
                {
                    Db.AddParam(cmd, "pat", "%" + q.ToLowerInvariant() + "%");
                }

                using (NpgsqlDataReader r = cmd.ExecuteReader())
                {
                    while (r.Read())
                    {
                        int oppId = r.GetInt32(0);
                        OpportunityCardVm card = new OpportunityCardVm();
                        card.OpportunityId = oppId;
                        card.Title = r.GetString(1);
                        card.Description = r.GetString(2);
                        card.Deadline = r.GetFieldValue<DateOnly>(3);
                        card.CategoryName = r.GetString(4);
                        card.PosterName = r.GetString(5);
                        card.LevelsLabel = EligibilityService.FormatLevelsLabel(r.GetBoolean(6), r.GetBoolean(7));
                        card.IsSaved = savedIds.Contains(oppId);
                        list.Add(card);
                    }
                }
            }
            return list;
        }

        private static OpportunityFormResult Fail(string error, OpportunityFormVm vm)
        {
            OpportunityFormResult res = new OpportunityFormResult();
            res.Ok = false;
            res.Error = error;
            res.FormVm = vm;
            return res;
        }

        public static OpportunityFormResult CreateFromForm(NpgsqlConnection conn, int postedBy, IFormCollection form)
        {
            OpportunityFormVm vm = new OpportunityFormVm();
            vm.Title = (form["title"].ToString() ?? "").Trim();
            vm.Description = (form["description"].ToString() ?? "").Trim();
            vm.Deadline = (form["deadline"].ToString() ?? "").Trim();
            vm.ApplicationUrl = (form["application_url"].ToString() ?? "").Trim();
            vm.CategoryId = (form["category_id"].ToString() ?? "").Trim();
            vm.GenderRequirement = (form["gender_requirement"].ToString() ?? "").Trim();
            vm.NationalityRequirement = (form["nationality_requirement"].ToString() ?? "").Trim();
            vm.InterestIds = ReadFormList(form, "interest_ids");
            vm.TargetLevels = ReadFormList(form, "target_levels");
            vm.MinGradeLevel = (form["min_grade_level"].ToString() ?? "").Trim();
            vm.MaxGradeLevel = (form["max_grade_level"].ToString() ?? "").Trim();
            vm.MinScorePercent = (form["min_score_percent"].ToString() ?? "").Trim();
            vm.TrackIds = ReadFormList(form, "track_ids");
            vm.MinYear = (form["min_year"].ToString() ?? "").Trim();
            vm.MaxYear = (form["max_year"].ToString() ?? "").Trim();
            vm.MinGpa = (form["min_gpa"].ToString() ?? "").Trim();
            vm.MajorIds = ReadFormList(form, "major_ids");

            if (string.IsNullOrEmpty(vm.Title) || vm.Title.Length > 150)
            {
                return Fail("Title is required (max 150 characters).", vm);
            }
            if (string.IsNullOrEmpty(vm.Description))
            {
                return Fail("Description is required.", vm);
            }

            DateOnly deadlineDate;
            if (!DateOnly.TryParseExact(vm.Deadline, "yyyy-MM-dd", out deadlineDate))
            {
                return Fail("Please enter a valid deadline date.", vm);
            }
            if (deadlineDate < Db.LocalToday())
            {
                return Fail("Deadline must be today or later.", vm);
            }

            string url = vm.ApplicationUrl;
            bool hasScheme = url.StartsWith("http://", StringComparison.Ordinal) || url.StartsWith("https://", StringComparison.Ordinal);
            if (string.IsNullOrEmpty(url) || url.Length > 500 || url.Contains(" ") || !hasScheme)
            {
                return Fail("Application link must be a valid http:// or https:// URL.", vm);
            }
            string afterScheme = url.Substring(url.IndexOf("://") + 3);
            if (afterScheme.Length == 0)
            {
                return Fail("Application link must be a valid http:// or https:// URL.", vm);
            }

            int categoryId;
            if (!int.TryParse(vm.CategoryId, out categoryId))
            {
                return Fail("Please select a valid category.", vm);
            }
            using (NpgsqlCommand catCmd = new NpgsqlCommand("SELECT 1 FROM CATEGORY WHERE category_id = @id", conn))
            {
                Db.AddParam(catCmd, "id", categoryId);
                if (catCmd.ExecuteScalar() == null)
                {
                    return Fail("Selected category is invalid.", vm);
                }
            }

            string? genderReq = string.IsNullOrEmpty(vm.GenderRequirement) ? null : vm.GenderRequirement;
            if (genderReq != null && !ContainsString(AuthService.Genders, genderReq))
            {
                return Fail("Selected gender requirement is invalid.", vm);
            }

            string? natReq = string.IsNullOrEmpty(vm.NationalityRequirement) ? null : vm.NationalityRequirement;
            if (natReq != null && !ContainsString(AuthService.OpportunityNationalities, natReq))
            {
                return Fail("Selected nationality requirement is invalid.", vm);
            }

            IdValidationResult intCheck = ValidateIdList(conn, vm.InterestIds, "INTEREST", "interest_id", "interests");
            if (intCheck.Error != null)
            {
                return Fail(intCheck.Error, vm);
            }
            if (intCheck.Ids == null || intCheck.Ids.Count == 0)
            {
                return Fail("Select at least one interest.", vm);
            }

            List<string> levels = new List<string>();
            foreach (string lvl in vm.TargetLevels)
            {
                if (lvl != "high_school" && lvl != "undergraduate")
                {
                    return Fail("Select High school, Undergraduate, or both.", vm);
                }
                if (!levels.Contains(lvl))
                {
                    levels.Add(lvl);
                }
            }
            if (levels.Count == 0)
            {
                return Fail("Select High school, Undergraduate, or both.", vm);
            }

            int? minG = null;
            int? maxG = null;
            decimal? minS = null;
            List<int> trackIds = new List<int>();
            if (levels.Contains("high_school"))
            {
                string? err;
                minG = ParseOptionalInt(vm.MinGradeLevel, "Min grade", 10, 12, out err);
                if (err != null) return Fail(err, vm);

                maxG = ParseOptionalInt(vm.MaxGradeLevel, "Max grade", 10, 12, out err);
                if (err != null) return Fail(err, vm);

                if (minG != null && maxG != null && minG.Value > maxG.Value)
                {
                    return Fail("High school min grade cannot exceed max grade.", vm);
                }

                minS = ParseOptionalDecimal(vm.MinScorePercent, "Min score %", 0m, 100m, out err);
                if (err != null) return Fail(err, vm);

                IdValidationResult trCheck = ValidateIdList(conn, vm.TrackIds, "TRACK", "track_id", "tracks");
                if (trCheck.Error != null) return Fail(trCheck.Error, vm);
                trackIds = trCheck.Ids!;
            }

            int? minY = null;
            int? maxY = null;
            decimal? minGpa = null;
            List<int> majorIds = new List<int>();
            if (levels.Contains("undergraduate"))
            {
                string? err;
                minY = ParseOptionalInt(vm.MinYear, "Min year", 1, 5, out err);
                if (err != null) return Fail(err, vm);

                maxY = ParseOptionalInt(vm.MaxYear, "Max year", 1, 5, out err);
                if (err != null) return Fail(err, vm);

                if (minY != null && maxY != null && minY.Value > maxY.Value)
                {
                    return Fail("Undergraduate min year cannot exceed max year.", vm);
                }

                minGpa = ParseOptionalDecimal(vm.MinGpa, "Min GPA", 0m, 4m, out err);
                if (err != null) return Fail(err, vm);

                IdValidationResult majCheck = ValidateIdList(conn, vm.MajorIds, "MAJOR", "major_id", "majors");
                if (majCheck.Error != null) return Fail(majCheck.Error, vm);
                majorIds = majCheck.Ids!;
            }

            using (NpgsqlTransaction tx = conn.BeginTransaction())
            {
                try
                {
                    int oppId;
                    string insertOppSql = @"
                        INSERT INTO OPPORTUNITY (
                            title, description, deadline, application_url, status,
                            gender_requirement, nationality_requirement, posted_by, category_id
                        )
                        VALUES (@t, @d, @dl, @u, 'active', @g, @n, @p, @c)
                        RETURNING opportunity_id";
                    using (NpgsqlCommand cmd = new NpgsqlCommand(insertOppSql, conn, tx))
                    {
                        Db.AddParam(cmd, "t", vm.Title);
                        Db.AddParam(cmd, "d", vm.Description);
                        Db.AddParam(cmd, "dl", deadlineDate);
                        Db.AddParam(cmd, "u", url);
                        Db.AddParam(cmd, "g", genderReq);
                        Db.AddParam(cmd, "n", natReq);
                        Db.AddParam(cmd, "p", postedBy);
                        Db.AddParam(cmd, "c", categoryId);
                        oppId = Convert.ToInt32(cmd.ExecuteScalar());
                    }

                    foreach (int iid in intCheck.Ids)
                    {
                        using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO OPPORTUNITY_INTEREST (opportunity_id, interest_id) VALUES (@o, @i)", conn, tx))
                        {
                            Db.AddParam(cmd, "o", oppId);
                            Db.AddParam(cmd, "i", iid);
                            cmd.ExecuteNonQuery();
                        }
                    }

                    if (levels.Contains("high_school"))
                    {
                        using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO HS_OPPORTUNITY (opportunity_id, min_grade_level, max_grade_level, min_score_percent) VALUES (@o, @minG, @maxG, @minS)", conn, tx))
                        {
                            Db.AddParam(cmd, "o", oppId);
                            Db.AddParam(cmd, "minG", minG);
                            Db.AddParam(cmd, "maxG", maxG);
                            Db.AddParam(cmd, "minS", minS);
                            cmd.ExecuteNonQuery();
                        }
                        foreach (int tid in trackIds)
                        {
                            using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO HS_OPPORTUNITY_TRACK (opportunity_id, track_id) VALUES (@o, @t)", conn, tx))
                            {
                                Db.AddParam(cmd, "o", oppId);
                                Db.AddParam(cmd, "t", tid);
                                cmd.ExecuteNonQuery();
                            }
                        }
                    }

                    if (levels.Contains("undergraduate"))
                    {
                        using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO UG_OPPORTUNITY (opportunity_id, min_year, max_year, min_gpa) VALUES (@o, @minY, @maxY, @minGpa)", conn, tx))
                        {
                            Db.AddParam(cmd, "o", oppId);
                            Db.AddParam(cmd, "minY", minY);
                            Db.AddParam(cmd, "maxY", maxY);
                            Db.AddParam(cmd, "minGpa", minGpa);
                            cmd.ExecuteNonQuery();
                        }
                        foreach (int mid in majorIds)
                        {
                            using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO UG_OPPORTUNITY_MAJOR (opportunity_id, major_id) VALUES (@o, @m)", conn, tx))
                            {
                                Db.AddParam(cmd, "o", oppId);
                                Db.AddParam(cmd, "m", mid);
                                cmd.ExecuteNonQuery();
                            }
                        }
                    }

                    tx.Commit();
                    OpportunityFormResult okRes = new OpportunityFormResult();
                    okRes.Ok = true;
                    okRes.FormVm = new OpportunityFormVm();
                    return okRes;
                }
                catch (PostgresException)
                {
                    tx.Rollback();
                    return Fail("Could not publish opportunity due to a database constraint.", vm);
                }
            }
        }

        private static int? ParseOptionalInt(string raw, string label, int lo, int hi, out string? error)
        {
            error = null;
            if (string.IsNullOrEmpty(raw))
            {
                return null;
            }
            int val;
            if (!int.TryParse(raw, out val))
            {
                error = label + " must be an integer.";
                return null;
            }
            if (val < lo || val > hi)
            {
                error = label + " must be between " + lo + " and " + hi + ".";
                return null;
            }
            return val;
        }

        private static decimal? ParseOptionalDecimal(string raw, string label, decimal lo, decimal hi, out string? error)
        {
            error = null;
            if (string.IsNullOrEmpty(raw))
            {
                return null;
            }
            decimal val;
            if (!decimal.TryParse(raw, out val))
            {
                error = label + " must be a number.";
                return null;
            }
            val = Math.Round(val, 2);
            if (val < lo || val > hi)
            {
                error = label + " must be between " + lo + " and " + hi + ".";
                return null;
            }
            return val;
        }
    }
}
