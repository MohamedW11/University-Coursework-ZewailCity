using System.Security.Claims;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.Mvc;
using Npgsql;
using OpportunityAccess.Data;
using OpportunityAccess.Services;

namespace OpportunityAccess.Controllers;

public class AuthController : Controller
{
    private readonly IConfiguration _config;

    public AuthController(IConfiguration config) => _config = config;

    private async Task SignInUserAsync(int userId, string username, string role)
    {
        var claims = new List<Claim>
        {
            new(ClaimTypes.NameIdentifier, userId.ToString()),
            new(ClaimTypes.Name, username),
            new(ClaimTypes.Role, role),
        };
        var identity = new ClaimsIdentity(claims, CookieAuthenticationDefaults.AuthenticationScheme);
        await HttpContext.SignInAsync(
            CookieAuthenticationDefaults.AuthenticationScheme,
            new ClaimsPrincipal(identity));
    }

    [HttpGet("/signup")]
    public IActionResult Signup()
    {
        var idStr = User.FindFirstValue(ClaimTypes.NameIdentifier);
        if (int.TryParse(idStr, out var existingId))
        {
            using var conn = Db.OpenConnection(_config);
            return Redirect(AuthService.GetRedirectPathForUser(conn, existingId));
        }

        ViewData["Role"] = "student";
        return View();
    }

    [HttpPost("/signup")]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> SignupPost()
    {
        var existingIdStr = User.FindFirstValue(ClaimTypes.NameIdentifier);
        if (int.TryParse(existingIdStr, out var existingId))
        {
            using var c = Db.OpenConnection(_config);
            return Redirect(AuthService.GetRedirectPathForUser(c, existingId));
        }

        var role = (Request.Form["role"].ToString() ?? "").Trim();
        var username = (Request.Form["username"].ToString() ?? "").Trim();
        var email = (Request.Form["email"].ToString() ?? "").Trim();
        var password = Request.Form["password"].ToString() ?? "";
        var orgName = (Request.Form["org_name"].ToString() ?? "").Trim();

        string? error = null;
        if (role is not ("student" or "provider"))
            error = "Please select Student or Provider.";
        else if (string.IsNullOrEmpty(username) || string.IsNullOrEmpty(email) || string.IsNullOrEmpty(password))
            error = "Username, email, and password are required.";
        else if (username.Length > 50 || email.Length > 100)
            error = "Username or email is too long.";
        else if (role == "provider" && string.IsNullOrEmpty(orgName))
            error = "Organization name is required for providers.";
        else if (role == "provider" && orgName.Length > 100)
            error = "Organization name must be 100 characters or fewer.";

        using var conn = Db.OpenConnection(_config);
        if (error is null)
        {
            using var checkCmd = Db.CreateCommand(conn, "SELECT 1 FROM APP_USER WHERE username = @u OR email = @e", null, ("u", username), ("e", email));
            if (checkCmd.ExecuteScalar() is not null)
                error = "Username or email is already registered.";
        }

        if (error is not null)
        {
            TempData["FlashError"] = error;
            ViewData["Role"] = role;
            ViewData["Username"] = username;
            ViewData["Email"] = email;
            ViewData["OrgName"] = orgName;
            return View("Signup");
        }

        int userId;
        using var tx = conn.BeginTransaction();
        try
        {
            using (var insCmd = Db.CreateCommand(conn,
                "INSERT INTO APP_USER (username, email, password_hash, is_active) VALUES (@u, @e, @h, TRUE) RETURNING user_id",
                tx, ("u", username), ("e", email), ("h", AuthService.HashPassword(password))))
            {
                userId = Convert.ToInt32(insCmd.ExecuteScalar());
            }

            if (role == "provider")
            {
                using var provCmd = Db.CreateCommand(conn,
                    "INSERT INTO PROVIDER (user_id, org_name, approval_status) VALUES (@id, @org, 'pending')",
                    tx, ("id", userId), ("org", orgName));
                provCmd.ExecuteNonQuery();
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

        HttpContext.Session.Clear();
        await SignInUserAsync(userId, username, role);
        return Redirect(AuthService.GetRedirectPathForUser(conn, userId));
    }

    [HttpGet("/login")]
    public IActionResult Login()
    {
        var idStr = User.FindFirstValue(ClaimTypes.NameIdentifier);
        if (int.TryParse(idStr, out var existingId))
        {
            using var conn = Db.OpenConnection(_config);
            return Redirect(AuthService.GetRedirectPathForUser(conn, existingId));
        }

        return View();
    }

    [HttpPost("/login")]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> LoginPost()
    {
        var existingIdStr = User.FindFirstValue(ClaimTypes.NameIdentifier);
        if (int.TryParse(existingIdStr, out var existingId))
        {
            using var c = Db.OpenConnection(_config);
            return Redirect(AuthService.GetRedirectPathForUser(c, existingId));
        }

        var identifier = (Request.Form["identifier"].ToString() ?? "").Trim();
        var password = Request.Form["password"].ToString() ?? "";

        using var conn = Db.OpenConnection(_config);
        int userId = 0;
        string username = "";
        string hash = "";
        bool isActive = false;
        bool found = false;

        using (var cmd = Db.CreateCommand(conn,
            "SELECT user_id, username, password_hash, is_active FROM APP_USER WHERE username = @id OR email = @id",
            null, ("id", identifier)))
        using (var r = cmd.ExecuteReader())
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

        var role = AuthService.GetUserRole(conn, userId);
        HttpContext.Session.Clear();
        await SignInUserAsync(userId, username, role);
        return Redirect(AuthService.GetRedirectPathForUser(conn, userId));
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
