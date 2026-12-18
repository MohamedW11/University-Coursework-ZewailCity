using System.Security.Claims;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Npgsql;
using OpportunityAccess.Data;
using OpportunityAccess.Models;
using OpportunityAccess.Services;

namespace OpportunityAccess.Controllers
{
    [Authorize(Roles = "provider")]
    public class ProviderController : Controller
    {
        private readonly IConfiguration _config;

        public ProviderController(IConfiguration config)
        {
            _config = config;
        }

        private int GetCurrentUserId()
        {
            return int.Parse(User.FindFirstValue(ClaimTypes.NameIdentifier)!);
        }

        private static ProviderInfoVm? LoadProvider(NpgsqlConnection conn, int userId)
        {
            using (NpgsqlCommand cmd = new NpgsqlCommand("SELECT user_id, org_name, approval_status, rejection_reason FROM PROVIDER WHERE user_id = @id", conn))
            {
                Db.AddParam(cmd, "id", userId);
                using (NpgsqlDataReader r = cmd.ExecuteReader())
                {
                    if (!r.Read())
                    {
                        return null;
                    }
                    ProviderInfoVm vm = new ProviderInfoVm();
                    vm.UserId = r.GetInt32(0);
                    vm.OrgName = r.GetString(1);
                    vm.ApprovalStatus = r.GetString(2);
                    vm.RejectionReason = r.IsDBNull(3) ? null : r.GetString(3);
                    return vm;
                }
            }
        }

        private IActionResult RenderDashboard(NpgsqlConnection conn, ProviderInfoVm provider, OpportunityFormVm? formVm)
        {
            DateOnly today = Db.LocalToday();
            List<OpportunityCardVm> opps = new List<OpportunityCardVm>();
            string sql =
                "SELECT " +
                "o.opportunity_id, o.title, o.deadline, o.status, c.name AS category_name, " +
                "EXISTS(SELECT 1 FROM HS_OPPORTUNITY hs WHERE hs.opportunity_id = o.opportunity_id) AS has_hs, " +
                "EXISTS(SELECT 1 FROM UG_OPPORTUNITY ug WHERE ug.opportunity_id = o.opportunity_id) AS has_ug " +
                "FROM OPPORTUNITY o " +
                "JOIN CATEGORY c ON c.category_id = o.category_id " +
                "WHERE o.posted_by = @id " +
                "ORDER BY o.opportunity_id DESC";

            using (NpgsqlCommand cmd = new NpgsqlCommand(sql, conn))
            {
                Db.AddParam(cmd, "id", GetCurrentUserId());
                using (NpgsqlDataReader r = cmd.ExecuteReader())
                {
                    while (r.Read())
                    {
                        DateOnly dl = r.GetFieldValue<DateOnly>(2);
                        OpportunityCardVm card = new OpportunityCardVm();
                        card.OpportunityId = r.GetInt32(0);
                        card.Title = r.GetString(1);
                        card.Deadline = dl;
                        card.Status = r.GetString(3);
                        card.CategoryName = r.GetString(4);
                        card.LevelsLabel = EligibilityService.FormatLevelsLabel(r.GetBoolean(5), r.GetBoolean(6));
                        card.IsExpired = dl < today;
                        opps.Add(card);
                    }
                }
            }

            ViewData["Provider"] = provider;
            ViewData["OpportunityForm"] = OpportunityService.BuildFormVm(conn, "/provider", false, formVm);
            return View("Dashboard", opps);
        }

        [HttpGet("/provider")]
        public IActionResult Dashboard()
        {
            using (NpgsqlConnection conn = Db.OpenConnection(_config))
            {
                ProviderInfoVm? provider = LoadProvider(conn, GetCurrentUserId());
                if (provider == null)
                {
                    return Forbid();
                }
                if (provider.ApprovalStatus != "approved")
                {
                    return View("Status", provider);
                }
                return RenderDashboard(conn, provider, null);
            }
        }

        [HttpPost("/provider")]
        [ValidateAntiForgeryToken]
        public IActionResult DashboardPost()
        {
            using (NpgsqlConnection conn = Db.OpenConnection(_config))
            {
                ProviderInfoVm? provider = LoadProvider(conn, GetCurrentUserId());
                if (provider == null || provider.ApprovalStatus != "approved")
                {
                    return Forbid();
                }

                OpportunityFormResult result = OpportunityService.CreateFromForm(conn, GetCurrentUserId(), Request.Form);
                if (result.Ok)
                {
                    TempData["FlashSuccess"] = "Opportunity published.";
                    return Redirect("/provider");
                }

                TempData["FlashError"] = result.Error;
                return RenderDashboard(conn, provider, result.FormVm);
            }
        }
    }
}
