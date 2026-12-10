using System.Security.Claims;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Npgsql;
using OpportunityAccess.Data;
using OpportunityAccess.Models;
using OpportunityAccess.Services;

namespace OpportunityAccess.Controllers;

[Authorize(Roles = "admin")]
public class AdminController : Controller
{
    private readonly IConfiguration _config;

    public AdminController(IConfiguration config) => _config = config;

    private int CurrentUserId => int.Parse(User.FindFirstValue(ClaimTypes.NameIdentifier)!);

    private static (bool Exists, bool IsSuperAdmin) LoadAdminInfo(NpgsqlConnection conn, int userId)
    {
        using var cmd = Db.CreateCommand(conn, "SELECT created_by FROM ADMIN WHERE user_id = @id", null, ("id", userId));
        using var r = cmd.ExecuteReader();
        if (!r.Read()) return (false, false);
        return (true, r.IsDBNull(0));
    }

    private IActionResult RenderDashboard(NpgsqlConnection conn, bool isSuperAdmin, OpportunityFormVm? oppForm = null, string adminUsername = "", string adminEmail = "")
    {
        var pending = new List<PendingProviderVm>();
        using (var cmd = Db.CreateCommand(conn, """
            SELECT p.user_id, p.org_name, u.username, u.email
            FROM PROVIDER p
            JOIN APP_USER u ON u.user_id = p.user_id
            WHERE p.approval_status = 'pending'
            ORDER BY p.user_id ASC
            """))
        using (var r = cmd.ExecuteReader())
        {
            while (r.Read())
            {
                pending.Add(new PendingProviderVm
                {
                    UserId = r.GetInt32(0),
                    OrgName = r.GetString(1),
                    Username = r.GetString(2),
                    Email = r.GetString(3),
                });
            }
        }

        var vm = new AdminDashboardVm
        {
            IsSuperAdmin = isSuperAdmin,
            PendingProviders = pending,
            OpportunityForm = OpportunityService.BuildFormVm(conn, "/admin", true, oppForm),
            AdminUsername = adminUsername,
            AdminEmail = adminEmail,
        };
        return View("Dashboard", vm);
    }

    [HttpGet("/admin")]
    public IActionResult Dashboard()
    {
        using var conn = Db.OpenConnection(_config);
        var (exists, isSuperAdmin) = LoadAdminInfo(conn, CurrentUserId);
        if (!exists) return Forbid();
        return RenderDashboard(conn, isSuperAdmin);
    }

    [HttpPost("/admin")]
    [ValidateAntiForgeryToken]
    public IActionResult DashboardPost()
    {
        using var conn = Db.OpenConnection(_config);
        var (exists, isSuperAdmin) = LoadAdminInfo(conn, CurrentUserId);
        if (!exists) return Forbid();

        var formType = (Request.Form["form_type"].ToString() ?? "").Trim();

        if (formType is "approve_provider" or "reject_provider")
        {
            if (!int.TryParse(Request.Form["provider_id"].ToString(), out var providerId))
            {
                TempData["FlashError"] = "Invalid provider selection.";
                return Redirect("/admin");
            }

            int affected;
            if (formType == "approve_provider")
            {
                using var cmd = Db.CreateCommand(conn, """
                    UPDATE PROVIDER
                    SET approval_status = 'approved', decided_at = @dt, rejection_reason = NULL, reviewed_by = @adm
                    WHERE user_id = @pid AND approval_status = 'pending'
                    """, null, ("dt", Db.LocalNow()), ("adm", CurrentUserId), ("pid", providerId));
                affected = cmd.ExecuteNonQuery();
                TempData[affected == 0 ? "FlashError" : "FlashSuccess"] = affected == 0 ? "Pending provider not found." : "Provider approved.";
            }
            else
            {
                var reason = (Request.Form["rejection_reason"].ToString() ?? "").Trim();
                if (string.IsNullOrEmpty(reason) || reason.Length > 255)
                {
                    TempData["FlashError"] = "Rejection reason is required (max 255 characters).";
                    return Redirect("/admin");
                }
                using var cmd = Db.CreateCommand(conn, """
                    UPDATE PROVIDER
                    SET approval_status = 'rejected', decided_at = @dt, rejection_reason = @r, reviewed_by = @adm
                    WHERE user_id = @pid AND approval_status = 'pending'
                    """, null, ("dt", Db.LocalNow()), ("r", reason), ("adm", CurrentUserId), ("pid", providerId));
                affected = cmd.ExecuteNonQuery();
                TempData[affected == 0 ? "FlashError" : "FlashInfo"] = affected == 0 ? "Pending provider not found." : "Provider rejected.";
            }
            return Redirect("/admin");
        }

        if (formType == "add_opportunity")
        {
            var (ok, error, formVm) = OpportunityService.CreateFromForm(conn, CurrentUserId, Request.Form);
            if (ok)
            {
                TempData["FlashSuccess"] = "Opportunity published.";
                return Redirect("/admin");
            }
            TempData["FlashError"] = error;
            return RenderDashboard(conn, isSuperAdmin, formVm);
        }

        if (formType == "add_admin")
        {
            if (!isSuperAdmin) return Forbid();

            var username = (Request.Form["username"].ToString() ?? "").Trim();
            var email = (Request.Form["email"].ToString() ?? "").Trim();
            var password = Request.Form["password"].ToString() ?? "";

            string? error = null;
            if (string.IsNullOrEmpty(username) || string.IsNullOrEmpty(email) || string.IsNullOrEmpty(password))
                error = "Username, email, and password are required.";
            else if (username.Length > 50 || email.Length > 100)
                error = "Username or email is too long.";
            else
            {
                using var checkCmd = Db.CreateCommand(conn, "SELECT 1 FROM APP_USER WHERE username = @u OR email = @e", null, ("u", username), ("e", email));
                if (checkCmd.ExecuteScalar() is not null)
                    error = "Username or email is already registered.";
            }

            if (error is not null)
            {
                TempData["FlashError"] = error;
                return RenderDashboard(conn, isSuperAdmin, null, username, email);
            }

            using var tx = conn.BeginTransaction();
            try
            {
                int newAdminId;
                using (var insCmd = Db.CreateCommand(conn,
                    "INSERT INTO APP_USER (username, email, password_hash, is_active) VALUES (@u, @e, @h, TRUE) RETURNING user_id",
                    tx, ("u", username), ("e", email), ("h", AuthService.HashPassword(password))))
                {
                    newAdminId = Convert.ToInt32(insCmd.ExecuteScalar());
                }
                using (var admCmd = Db.CreateCommand(conn,
                    "INSERT INTO ADMIN (user_id, created_by) VALUES (@id, @by)",
                    tx, ("id", newAdminId), ("by", CurrentUserId)))
                {
                    admCmd.ExecuteNonQuery();
                }
                tx.Commit();
                TempData["FlashSuccess"] = $"Admin '{username}' created.";
                return Redirect("/admin");
            }
            catch (PostgresException)
            {
                tx.Rollback();
                TempData["FlashError"] = "Could not create admin account.";
                return RenderDashboard(conn, isSuperAdmin, null, username, email);
            }
        }

        TempData["FlashError"] = "Unknown action.";
        return RenderDashboard(conn, isSuperAdmin);
    }
}
