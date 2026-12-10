using System.Security.Claims;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Npgsql;
using OpportunityAccess.Data;
using OpportunityAccess.Models;
using OpportunityAccess.Services;

namespace OpportunityAccess.Controllers;

[Authorize(Roles = "provider")]
public class ProviderController : Controller
{
    private readonly IConfiguration _config;

    public ProviderController(IConfiguration config) => _config = config;

    private int CurrentUserId => int.Parse(User.FindFirstValue(ClaimTypes.NameIdentifier)!);

    private static ProviderInfoVm? LoadProvider(NpgsqlConnection conn, int userId)
    {
        using var cmd = Db.CreateCommand(conn, "SELECT user_id, org_name, approval_status, rejection_reason FROM PROVIDER WHERE user_id = @id", null, ("id", userId));
        using var r = cmd.ExecuteReader();
        if (!r.Read()) return null;
        return new ProviderInfoVm
        {
            UserId = r.GetInt32(0),
            OrgName = r.GetString(1),
            ApprovalStatus = r.GetString(2),
            RejectionReason = r.IsDBNull(3) ? null : r.GetString(3),
        };
    }

    private IActionResult RenderDashboard(NpgsqlConnection conn, ProviderInfoVm provider, OpportunityFormVm? formVm = null)
    {
        var today = Db.LocalToday();
        var opps = new List<OpportunityCardVm>();
        using (var cmd = Db.CreateCommand(conn, """
            SELECT
                o.opportunity_id, o.title, o.deadline, o.status, c.name AS category_name,
                EXISTS(SELECT 1 FROM HS_OPPORTUNITY hs WHERE hs.opportunity_id = o.opportunity_id) AS has_hs,
                EXISTS(SELECT 1 FROM UG_OPPORTUNITY ug WHERE ug.opportunity_id = o.opportunity_id) AS has_ug
            FROM OPPORTUNITY o
            JOIN CATEGORY c ON c.category_id = o.category_id
            WHERE o.posted_by = @id
            ORDER BY o.opportunity_id DESC
            """, null, ("id", CurrentUserId)))
        using (var r = cmd.ExecuteReader())
        {
            while (r.Read())
            {
                var dl = r.GetFieldValue<DateOnly>(2);
                opps.Add(new OpportunityCardVm
                {
                    OpportunityId = r.GetInt32(0),
                    Title = r.GetString(1),
                    Deadline = dl,
                    Status = r.GetString(3),
                    CategoryName = r.GetString(4),
                    LevelsLabel = EligibilityService.FormatLevelsLabel(r.GetBoolean(5), r.GetBoolean(6)),
                    IsExpired = dl < today,
                });
            }
        }

        ViewData["Provider"] = provider;
        ViewData["OpportunityForm"] = OpportunityService.BuildFormVm(conn, "/provider", false, formVm);
        return View("Dashboard", opps);
    }

    [HttpGet("/provider")]
    public IActionResult Dashboard()
    {
        using var conn = Db.OpenConnection(_config);
        var provider = LoadProvider(conn, CurrentUserId);
        if (provider is null) return Forbid();
        if (provider.ApprovalStatus != "approved") return View("Status", provider);
        return RenderDashboard(conn, provider);
    }

    [HttpPost("/provider")]
    [ValidateAntiForgeryToken]
    public IActionResult DashboardPost()
    {
        using var conn = Db.OpenConnection(_config);
        var provider = LoadProvider(conn, CurrentUserId);
        if (provider is null || provider.ApprovalStatus != "approved")
            return Forbid();

        var (ok, error, formVm) = OpportunityService.CreateFromForm(conn, CurrentUserId, Request.Form);
        if (ok)
        {
            TempData["FlashSuccess"] = "Opportunity published.";
            return Redirect("/provider");
        }

        TempData["FlashError"] = error;
        return RenderDashboard(conn, provider, formVm);
    }
}
