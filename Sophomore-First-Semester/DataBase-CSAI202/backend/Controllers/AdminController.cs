using System.Security.Claims;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Npgsql;
using OpportunityAccess.Data;
using OpportunityAccess.Models;
using OpportunityAccess.Services;

namespace OpportunityAccess.Controllers
{
    [Authorize(Roles = "admin")]
    public class AdminController : Controller
    {
        private readonly IConfiguration _config;

        public AdminController(IConfiguration config)
        {
            _config = config;
        }

        private int GetCurrentUserId()
        {
            return int.Parse(User.FindFirstValue(ClaimTypes.NameIdentifier)!);
        }

        private static bool LoadAdminInfo(NpgsqlConnection conn, int userId, out bool isSuperAdmin)
        {
            isSuperAdmin = false;
            using (NpgsqlCommand cmd = new NpgsqlCommand("SELECT created_by FROM ADMIN WHERE user_id = @id", conn))
            {
                Db.AddParam(cmd, "id", userId);
                using (NpgsqlDataReader r = cmd.ExecuteReader())
                {
                    if (!r.Read())
                    {
                        return false;
                    }
                    isSuperAdmin = r.IsDBNull(0);
                    return true;
                }
            }
        }

        private IActionResult RenderDashboard(NpgsqlConnection conn, bool isSuperAdmin, OpportunityFormVm? oppForm, string adminUsername, string adminEmail)
        {
            List<PendingProviderVm> pending = new List<PendingProviderVm>();
            string sql =
                "SELECT p.user_id, p.org_name, u.username, u.email " +
                "FROM PROVIDER p " +
                "JOIN APP_USER u ON u.user_id = p.user_id " +
                "WHERE p.approval_status = 'pending' " +
                "ORDER BY p.user_id ASC";

            using (NpgsqlCommand cmd = new NpgsqlCommand(sql, conn))
            {
                using (NpgsqlDataReader r = cmd.ExecuteReader())
                {
                    while (r.Read())
                    {
                        PendingProviderVm item = new PendingProviderVm();
                        item.UserId = r.GetInt32(0);
                        item.OrgName = r.GetString(1);
                        item.Username = r.GetString(2);
                        item.Email = r.GetString(3);
                        pending.Add(item);
                    }
                }
            }

            AdminDashboardVm vm = new AdminDashboardVm();
            vm.IsSuperAdmin = isSuperAdmin;
            vm.PendingProviders = pending;
            vm.OpportunityForm = OpportunityService.BuildFormVm(conn, "/admin", true, oppForm);
            vm.AdminUsername = adminUsername;
            vm.AdminEmail = adminEmail;
            return View("Dashboard", vm);
        }

        [HttpGet("/admin")]
        public IActionResult Dashboard()
        {
            using (NpgsqlConnection conn = Db.OpenConnection(_config))
            {
                bool isSuperAdmin;
                if (!LoadAdminInfo(conn, GetCurrentUserId(), out isSuperAdmin))
                {
                    return Forbid();
                }
                return RenderDashboard(conn, isSuperAdmin, null, "", "");
            }
        }

        [HttpPost("/admin")]
        [ValidateAntiForgeryToken]
        public IActionResult DashboardPost()
        {
            using (NpgsqlConnection conn = Db.OpenConnection(_config))
            {
                bool isSuperAdmin;
                if (!LoadAdminInfo(conn, GetCurrentUserId(), out isSuperAdmin))
                {
                    return Forbid();
                }

                string formType = Request.Form["form_type"].ToString().Trim();

                if (formType == "approve_provider" || formType == "reject_provider")
                {
                    int providerId;
                    if (!int.TryParse(Request.Form["provider_id"].ToString(), out providerId))
                    {
                        TempData["FlashError"] = "Invalid provider selection.";
                        return Redirect("/admin");
                    }

                    int affected;
                    if (formType == "approve_provider")
                    {
                        string sql =
                            "UPDATE PROVIDER " +
                            "SET approval_status = 'approved', decided_at = @dt, rejection_reason = NULL, reviewed_by = @adm " +
                            "WHERE user_id = @pid AND approval_status = 'pending'";
                        using (NpgsqlCommand cmd = new NpgsqlCommand(sql, conn))
                        {
                            Db.AddParam(cmd, "dt", Db.LocalNow());
                            Db.AddParam(cmd, "adm", GetCurrentUserId());
                            Db.AddParam(cmd, "pid", providerId);
                            affected = cmd.ExecuteNonQuery();
                        }
                        if (affected == 0)
                        {
                            TempData["FlashError"] = "Pending provider not found.";
                        }
                        else
                        {
                            TempData["FlashSuccess"] = "Provider approved.";
                        }
                    }
                    else
                    {
                        string reason = Request.Form["rejection_reason"].ToString().Trim();
                        if (string.IsNullOrEmpty(reason) || reason.Length > 255)
                        {
                            TempData["FlashError"] = "Rejection reason is required (max 255 characters).";
                            return Redirect("/admin");
                        }
                        string sql =
                            "UPDATE PROVIDER " +
                            "SET approval_status = 'rejected', decided_at = @dt, rejection_reason = @r, reviewed_by = @adm " +
                            "WHERE user_id = @pid AND approval_status = 'pending'";
                        using (NpgsqlCommand cmd = new NpgsqlCommand(sql, conn))
                        {
                            Db.AddParam(cmd, "dt", Db.LocalNow());
                            Db.AddParam(cmd, "r", reason);
                            Db.AddParam(cmd, "adm", GetCurrentUserId());
                            Db.AddParam(cmd, "pid", providerId);
                            affected = cmd.ExecuteNonQuery();
                        }
                        if (affected == 0)
                        {
                            TempData["FlashError"] = "Pending provider not found.";
                        }
                        else
                        {
                            TempData["FlashInfo"] = "Provider rejected.";
                        }
                    }
                    return Redirect("/admin");
                }

                if (formType == "add_opportunity")
                {
                    OpportunityFormResult result = OpportunityService.CreateFromForm(conn, GetCurrentUserId(), Request.Form);
                    if (result.Ok)
                    {
                        TempData["FlashSuccess"] = "Opportunity published.";
                        return Redirect("/admin");
                    }
                    TempData["FlashError"] = result.Error;
                    return RenderDashboard(conn, isSuperAdmin, result.FormVm, "", "");
                }

                if (formType == "add_admin")
                {
                    if (!isSuperAdmin)
                    {
                        return Forbid();
                    }

                    string username = Request.Form["username"].ToString().Trim();
                    string email = Request.Form["email"].ToString().Trim();
                    string password = Request.Form["password"].ToString();

                    string? error = null;
                    if (string.IsNullOrEmpty(username) || string.IsNullOrEmpty(email) || string.IsNullOrEmpty(password))
                    {
                        error = "Username, email, and password are required.";
                    }
                    else if (username.Length > 50 || email.Length > 100)
                    {
                        error = "Username or email is too long.";
                    }
                    else
                    {
                        using (NpgsqlCommand checkCmd = new NpgsqlCommand("SELECT 1 FROM APP_USER WHERE username = @u OR email = @e", conn))
                        {
                            Db.AddParam(checkCmd, "u", username);
                            Db.AddParam(checkCmd, "e", email);
                            if (checkCmd.ExecuteScalar() != null)
                            {
                                error = "Username or email is already registered.";
                            }
                        }
                    }

                    if (error != null)
                    {
                        TempData["FlashError"] = error;
                        return RenderDashboard(conn, isSuperAdmin, null, username, email);
                    }

                    using (NpgsqlTransaction tx = conn.BeginTransaction())
                    {
                        try
                        {
                            int newAdminId;
                            using (NpgsqlCommand insCmd = new NpgsqlCommand(
                                "INSERT INTO APP_USER (username, email, password_hash, is_active) VALUES (@u, @e, @h, TRUE) RETURNING user_id",
                                conn, tx))
                            {
                                Db.AddParam(insCmd, "u", username);
                                Db.AddParam(insCmd, "e", email);
                                Db.AddParam(insCmd, "h", AuthService.HashPassword(password));
                                newAdminId = Convert.ToInt32(insCmd.ExecuteScalar());
                            }
                            using (NpgsqlCommand admCmd = new NpgsqlCommand(
                                "INSERT INTO ADMIN (user_id, created_by) VALUES (@id, @by)",
                                conn, tx))
                            {
                                Db.AddParam(admCmd, "id", newAdminId);
                                Db.AddParam(admCmd, "by", GetCurrentUserId());
                                admCmd.ExecuteNonQuery();
                            }
                            tx.Commit();
                            TempData["FlashSuccess"] = "Admin '" + username + "' created.";
                            return Redirect("/admin");
                        }
                        catch (PostgresException)
                        {
                            tx.Rollback();
                            TempData["FlashError"] = "Could not create admin account.";
                            return RenderDashboard(conn, isSuperAdmin, null, username, email);
                        }
                    }
                }

                TempData["FlashError"] = "Unknown action.";
                return RenderDashboard(conn, isSuperAdmin, null, "", "");
            }
        }
    }
}
