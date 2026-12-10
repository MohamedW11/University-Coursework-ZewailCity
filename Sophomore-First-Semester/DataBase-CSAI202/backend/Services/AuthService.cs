using Microsoft.AspNetCore.Identity;
using Npgsql;
using OpportunityAccess.Data;
using OpportunityAccess.Models;

namespace OpportunityAccess.Services;

public static class AuthService
{
    public static readonly string[] Genders = { "Male", "Female" };

    public static readonly string[] Nationalities =
    {
        "Egyptian", "Saudi", "Emirati", "Jordanian", "Palestinian", "Sudanese", "Syrian", "Other"
    };

    public static readonly string[] OpportunityNationalities =
        Nationalities.Where(n => n != "Other").ToArray();

    public static readonly TeamMember[] TeamMembers =
    {
        new("Mohamed Wael Khalaf", "202500952"),
        new("Abdelrahman Wael Ibrahim", "202509555"),
        new("Mohamed Adel Ashmawy", "202500171"),
        new("Saeed Mohamed", "202400436"),
    };

    private static readonly PasswordHasher<object> Hasher = new();

    public static string HashPassword(string password) =>
        Hasher.HashPassword(null!, password);

    public static bool VerifyPassword(string hash, string password)
    {
        try
        {
            return Hasher.VerifyHashedPassword(null!, hash, password) != PasswordVerificationResult.Failed;
        }
        catch (FormatException)
        {
            return false;
        }
    }

    public static string GetUserRole(NpgsqlConnection conn, int userId)
    {
        using (var cmd = Db.CreateCommand(conn, "SELECT 1 FROM ADMIN WHERE user_id = @id", null, ("id", userId)))
        {
            if (cmd.ExecuteScalar() is not null) return "admin";
        }
        using (var cmd = Db.CreateCommand(conn, "SELECT 1 FROM PROVIDER WHERE user_id = @id", null, ("id", userId)))
        {
            if (cmd.ExecuteScalar() is not null) return "provider";
        }
        return "student";
    }

    public static bool IsStudentOnboarded(NpgsqlConnection conn, int userId)
    {
        string? level;
        using (var cmd = Db.CreateCommand(conn, "SELECT education_level FROM STUDENT WHERE user_id = @id", null, ("id", userId)))
        {
            level = cmd.ExecuteScalar() as string;
        }
        if (string.IsNullOrEmpty(level)) return false;

        var subTable = level == "high_school" ? "HS_STUDENT" : "UG_STUDENT";
        using (var subCmd = Db.CreateCommand(conn, $"SELECT 1 FROM {subTable} WHERE user_id = @id", null, ("id", userId)))
        {
            if (subCmd.ExecuteScalar() is null) return false;
        }

        using var intCmd = Db.CreateCommand(conn, "SELECT 1 FROM STUDENT_INTEREST WHERE student_id = @id LIMIT 1", null, ("id", userId));
        return intCmd.ExecuteScalar() is not null;
    }

    public static string GetRedirectPathForUser(NpgsqlConnection conn, int userId)
    {
        var role = GetUserRole(conn, userId);
        if (role == "admin") return "/admin";
        if (role == "provider") return "/provider";
        return IsStudentOnboarded(conn, userId) ? "/opportunities" : "/onboarding";
    }
}
