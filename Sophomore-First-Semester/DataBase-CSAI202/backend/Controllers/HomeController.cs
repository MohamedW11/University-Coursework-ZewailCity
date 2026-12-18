using System.Security.Claims;
using Microsoft.AspNetCore.Mvc;
using Npgsql;
using OpportunityAccess.Data;
using OpportunityAccess.Services;

namespace OpportunityAccess.Controllers
{
    public class HomeController : Controller
    {
        private readonly IConfiguration _config;

        public HomeController(IConfiguration config)
        {
            _config = config;
        }

        [HttpGet("/")]
        public IActionResult Index()
        {
            return View(AuthService.TeamMembers);
        }

        [HttpGet("/dashboard")]
        public IActionResult Dashboard()
        {
            string? idStr = User.FindFirstValue(ClaimTypes.NameIdentifier);
            int userId;
            if (!int.TryParse(idStr, out userId))
            {
                return Redirect("/login");
            }

            using (NpgsqlConnection conn = Db.OpenConnection(_config))
            {
                return Redirect(AuthService.GetRedirectPathForUser(conn, userId));
            }
        }
    }
}
