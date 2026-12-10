using System.Security.Claims;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.HttpOverrides;
using Microsoft.Extensions.FileProviders;
using OpportunityAccess.Data;
using OpportunityAccess.Services;

Db.LoadEnv();

var builder = WebApplication.CreateBuilder(args);

if (args.Contains("--seed"))
{
    Seeder.SeedDatabase(builder.Configuration);
    return;
}

builder.Services.AddControllersWithViews()
    .AddJsonOptions(options =>
    {
        options.JsonSerializerOptions.PropertyNamingPolicy = null;
    });

builder.Services.AddDistributedMemoryCache();
builder.Services.AddSession(options =>
{
    options.Cookie.HttpOnly = true;
    options.Cookie.IsEssential = true;
});

builder.Services.AddAntiforgery(options =>
{
    options.HeaderName = "X-CSRFToken";
    options.FormFieldName = "csrf_token";
});

builder.Services.AddAuthentication(CookieAuthenticationDefaults.AuthenticationScheme)
    .AddCookie(options =>
    {
        options.LoginPath = "/login";
        options.Cookie.HttpOnly = true;
        options.Events = new CookieAuthenticationEvents
        {
            OnRedirectToAccessDenied = context =>
            {
                context.Response.StatusCode = 403;
                return Task.CompletedTask;
            },
            OnValidatePrincipal = context =>
            {
                var idStr = context.Principal?.FindFirstValue(ClaimTypes.NameIdentifier);
                if (!int.TryParse(idStr, out var userId))
                {
                    context.RejectPrincipal();
                    return Task.CompletedTask;
                }

                using var conn = Db.OpenConnection(builder.Configuration);
                bool active = false;
                using (var cmd = Db.CreateCommand(conn, "SELECT is_active FROM APP_USER WHERE user_id = @id", null, ("id", userId)))
                {
                    var res = cmd.ExecuteScalar();
                    if (res is bool b) active = b;
                }
                if (!active)
                {
                    context.RejectPrincipal();
                    return context.HttpContext.SignOutAsync(CookieAuthenticationDefaults.AuthenticationScheme);
                }

                var role = AuthService.GetUserRole(conn, userId);
                var currentRole = context.Principal?.FindFirstValue(ClaimTypes.Role);
                if (currentRole != role)
                {
                    context.RejectPrincipal();
                    return context.HttpContext.SignOutAsync(CookieAuthenticationDefaults.AuthenticationScheme);
                }
                return Task.CompletedTask;
            }
        };
    });

builder.Services.AddAuthorization();

var app = builder.Build();

app.UseForwardedHeaders(new ForwardedHeadersOptions
{
    ForwardedHeaders = ForwardedHeaders.XForwardedFor | ForwardedHeaders.XForwardedProto
});

var staticCandidates = new[]
{
    Path.GetFullPath(Path.Combine(app.Environment.ContentRootPath, "..", "frontend", "static")),
    Path.Combine(app.Environment.ContentRootPath, "frontend", "static"),
    Path.Combine(app.Environment.ContentRootPath, "wwwroot"),
};
var staticRoot = staticCandidates.FirstOrDefault(Directory.Exists) ?? staticCandidates[0];
Directory.CreateDirectory(staticRoot);

app.UseStaticFiles(new StaticFileOptions
{
    FileProvider = new PhysicalFileProvider(staticRoot),
    RequestPath = "/static"
});

app.UseRouting();
app.UseSession();
app.UseAuthentication();
app.UseAuthorization();

app.MapControllers();

app.Run();

public partial class Program { }
