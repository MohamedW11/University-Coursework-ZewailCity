using System;
using System.Collections.Generic;
using Microsoft.AspNetCore.Identity;
using Npgsql;
using OpportunityAccess.Data;
using OpportunityAccess.Models;

namespace OpportunityAccess.Services
{
    public static class AuthService
    {
        public static readonly string[] Genders = new string[] { "Male", "Female" };

        public static readonly string[] Nationalities = new string[]
        {
            "Egyptian", "Saudi", "Emirati", "Jordanian", "Palestinian", "Sudanese", "Syrian", "Other"
        };

        public static readonly string[] OpportunityNationalities = new string[]
        {
            "Egyptian", "Saudi", "Emirati", "Jordanian", "Palestinian", "Sudanese", "Syrian"
        };

        public static readonly TeamMember[] TeamMembers = new TeamMember[]
        {
            new TeamMember("Mohamed Wael Khalaf", "202500952"),
            new TeamMember("Abdelrahman Wael Ibrahim", "202509555"),
            new TeamMember("Mohamed Adel Ashmawy", "202500171"),
            new TeamMember("Saeed Mohamed", "202400436")
        };

        private static readonly PasswordHasher<object> Hasher = new PasswordHasher<object>();

        public static string HashPassword(string password)
        {
            return Hasher.HashPassword(new object(), password);
        }

        public static bool VerifyPassword(string hash, string password)
        {
            try
            {
                PasswordVerificationResult result = Hasher.VerifyHashedPassword(new object(), hash, password);
                return result != PasswordVerificationResult.Failed;
            }
            catch (FormatException)
            {
                return false;
            }
        }

        public static string GetUserRole(NpgsqlConnection conn, int userId)
        {
            using (NpgsqlCommand cmd = new NpgsqlCommand("SELECT 1 FROM ADMIN WHERE user_id = @id", conn))
            {
                Db.AddParam(cmd, "id", userId);
                if (cmd.ExecuteScalar() != null)
                {
                    return "admin";
                }
            }

            using (NpgsqlCommand cmd = new NpgsqlCommand("SELECT 1 FROM PROVIDER WHERE user_id = @id", conn))
            {
                Db.AddParam(cmd, "id", userId);
                if (cmd.ExecuteScalar() != null)
                {
                    return "provider";
                }
            }

            return "student";
        }

        public static bool IsStudentOnboarded(NpgsqlConnection conn, int userId)
        {
            string? level = null;
            using (NpgsqlCommand cmd = new NpgsqlCommand("SELECT education_level FROM STUDENT WHERE user_id = @id", conn))
            {
                Db.AddParam(cmd, "id", userId);
                object? res = cmd.ExecuteScalar();
                if (res != null)
                {
                    level = res.ToString();
                }
            }

            if (string.IsNullOrEmpty(level))
            {
                return false;
            }

            string subTable = (level == "high_school") ? "HS_STUDENT" : "UG_STUDENT";
            using (NpgsqlCommand subCmd = new NpgsqlCommand("SELECT 1 FROM " + subTable + " WHERE user_id = @id", conn))
            {
                Db.AddParam(subCmd, "id", userId);
                if (subCmd.ExecuteScalar() == null)
                {
                    return false;
                }
            }

            using (NpgsqlCommand intCmd = new NpgsqlCommand("SELECT 1 FROM STUDENT_INTEREST WHERE student_id = @id LIMIT 1", conn))
            {
                Db.AddParam(intCmd, "id", userId);
                return intCmd.ExecuteScalar() != null;
            }
        }

        public static string GetRedirectPathForUser(NpgsqlConnection conn, int userId)
        {
            string role = GetUserRole(conn, userId);
            if (role == "admin")
            {
                return "/admin";
            }
            if (role == "provider")
            {
                return "/provider";
            }
            if (IsStudentOnboarded(conn, userId))
            {
                return "/opportunities";
            }
            return "/onboarding";
        }
    }
}
