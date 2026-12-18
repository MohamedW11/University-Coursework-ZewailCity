using System.Security.Claims;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.Mvc;
using Npgsql;
using OpportunityAccess.Data;
using OpportunityAccess.Services;

namespace OpportunityAccess.Controllers
{
    public class AuthController : Controller
    {
        private readonly IConfiguration _config;

        public AuthController(IConfiguration config)
        {
            _config = config;
        }

        private async Task SignInUserAsync(int userId, string username, string role)
        {
            List<Claim> claims = new List<Claim>
            {
                new Claim(ClaimTypes.NameIdentifier, userId.ToString()),
                new Claim(ClaimTypes.Name, username),
                new Claim(ClaimTypes.Role, role)
            };
            ClaimsIdentity identity = new ClaimsIdentity(claims, CookieAuthenticationDefaults.AuthenticationScheme);
            await HttpContext.SignInAsync(
                CookieAuthenticationDefaults.AuthenticationScheme,
                new ClaimsPrincipal(identity));
        }

        [HttpGet("/signup")]
        public IActionResult Signup()
        {
            string? idStr = User.FindFirstValue(ClaimTypes.NameIdentifier);
            int existingId;
            if (int.TryParse(idStr, out existingId))
            {
                using (NpgsqlConnection conn = Db.OpenConnection(_config))
                {
                    return Redirect(AuthService.GetRedirectPathForUser(conn, existingId));
                }
            }

            ViewData["Role"] = "student";
            return View();
        }

        [HttpPost("/signup")]
        [ValidateAntiForgeryToken]
        public async Task<IActionResult> SignupPost()
        {
            string? existingIdStr = User.FindFirstValue(ClaimTypes.NameIdentifier);
            int existingId;
            if (int.TryParse(existingIdStr, out existingId))
            {
                using (NpgsqlConnection c = Db.OpenConnection(_config))
                {
                    return Redirect(AuthService.GetRedirectPathForUser(c, existingId));
                }
            }

            string role = Request.Form["role"].ToString().Trim();
            string username = Request.Form["username"].ToString().Trim();
            string email = Request.Form["email"].ToString().Trim();
            string password = Request.Form["password"].ToString();
            string orgName = Request.Form["org_name"].ToString().Trim();

            string? error = null;
            if (role != "student" && role != "provider")
            {
                error = "Please select Student or Provider.";
            }
            else if (string.IsNullOrEmpty(username) || string.IsNullOrEmpty(email) || string.IsNullOrEmpty(password))
            {
                error = "Username, email, and password are required.";
            }
            else if (username.Length > 50 || email.Length > 100)
            {
                error = "Username or email is too long.";
            }
            else if (role == "provider" && string.IsNullOrEmpty(orgName))
            {
                error = "Organization name is required for providers.";
            }
            else if (role == "provider" && orgName.Length > 100)
            {
                error = "Organization name must be 100 characters or fewer.";
            }

            using (NpgsqlConnection conn = Db.OpenConnection(_config))
            {
                if (error == null)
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
                    ViewData["Role"] = role;
                    ViewData["Username"] = username;
                    ViewData["Email"] = email;
                    ViewData["OrgName"] = orgName;
                    return View("Signup");
                }

                int userId;
                using (NpgsqlTransaction tx = conn.BeginTransaction())
                {
                    try
                    {
                        using (NpgsqlCommand insCmd = new NpgsqlCommand(
                            "INSERT INTO APP_USER (username, email, password_hash, is_active) VALUES (@u, @e, @h, TRUE) RETURNING user_id",
                            conn, tx))
                        {
                            Db.AddParam(insCmd, "u", username);
                            Db.AddParam(insCmd, "e", email);
                            Db.AddParam(insCmd, "h", AuthService.HashPassword(password));
                            userId = Convert.ToInt32(insCmd.ExecuteScalar());
                        }

                        if (role == "provider")
                        {
                            using (NpgsqlCommand provCmd = new NpgsqlCommand(
                                "INSERT INTO PROVIDER (user_id, org_name, approval_status) VALUES (@id, @org, 'pending')",
                                conn, tx))
                            {
                                Db.AddParam(provCmd, "id", userId);
                                Db.AddParam(provCmd, "org", orgName);
                                provCmd.ExecuteNonQuery();
                            }
                        }

                        tx.Commit();
                    }
                    catch (PostgresException)
                    {
                        tx.Rollback();
                        TempData["FlashError"] = "Username or email is already registered.";
                        ViewData["Role"] = role;
                        ViewData["Username"] = username;
                        ViewData["Email"] = email;
                        ViewData["OrgName"] = orgName;
                        return View("Signup");
                    }
                }

                HttpContext.Session.Clear();
                await SignInUserAsync(userId, username, role);
                return Redirect(AuthService.GetRedirectPathForUser(conn, userId));
            }
        }

        [HttpGet("/login")]
        public IActionResult Login()
        {
            string? idStr = User.FindFirstValue(ClaimTypes.NameIdentifier);
            int existingId;
            if (int.TryParse(idStr, out existingId))
            {
                using (NpgsqlConnection conn = Db.OpenConnection(_config))
                {
                    return Redirect(AuthService.GetRedirectPathForUser(conn, existingId));
                }
            }

            return View();
        }

        [HttpPost("/login")]
        [ValidateAntiForgeryToken]
        public async Task<IActionResult> LoginPost()
        {
            string? existingIdStr = User.FindFirstValue(ClaimTypes.NameIdentifier);
            int existingId;
            if (int.TryParse(existingIdStr, out existingId))
            {
                using (NpgsqlConnection c = Db.OpenConnection(_config))
                {
                    return Redirect(AuthService.GetRedirectPathForUser(c, existingId));
                }
            }

            string identifier = Request.Form["identifier"].ToString().Trim();
            string password = Request.Form["password"].ToString();

            using (NpgsqlConnection conn = Db.OpenConnection(_config))
            {
                int userId = 0;
                string username = "";
                string hash = "";
                bool isActive = false;
                bool found = false;

                using (NpgsqlCommand cmd = new NpgsqlCommand(
                    "SELECT user_id, username, password_hash, is_active FROM APP_USER WHERE username = @id OR email = @id",
                    conn))
                {
                    Db.AddParam(cmd, "id", identifier);
                    using (NpgsqlDataReader r = cmd.ExecuteReader())
                    {
                        if (r.Read())
                        {
                            found = true;
                            userId = r.GetInt32(0);
                            username = r.GetString(1);
                            hash = r.GetString(2);
                            isActive = r.GetBoolean(3);
                        }
                    }
                }

                if (!found || !AuthService.VerifyPassword(hash, password))
                {
                    TempData["FlashError"] = "Invalid username/email or password.";
                    ViewData["Identifier"] = identifier;
                    return View("Login");
                }

                if (!isActive)
                {
                    TempData["FlashError"] = "Your account has been deactivated. Contact an administrator.";
                    ViewData["Identifier"] = identifier;
                    return View("Login");
                }

                string role = AuthService.GetUserRole(conn, userId);
                HttpContext.Session.Clear();
                await SignInUserAsync(userId, username, role);
                return Redirect(AuthService.GetRedirectPathForUser(conn, userId));
            }
        }

        [HttpPost("/logout")]
        [ValidateAntiForgeryToken]
        public async Task<IActionResult> Logout()
        {
            HttpContext.Session.Clear();
            await HttpContext.SignOutAsync(CookieAuthenticationDefaults.AuthenticationScheme);
            TempData["FlashInfo"] = "You have been logged out.";
            return Redirect("/login");
        }
    }
}
