using System.IO;
using System.Security.Claims;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.HttpOverrides;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.FileProviders;
using Npgsql;
using OpportunityAccess.Data;
using OpportunityAccess.Services;

namespace OpportunityAccess
{
    public class Program
    {
        public static void Main(string[] args)
        {
            Db.LoadEnv();

            WebApplicationBuilder builder = WebApplication.CreateBuilder(args);

            foreach (string arg in args)
            {
                if (arg == "--seed")
                {
                    Seeder.SeedDatabase(builder.Configuration);
                    return;
                }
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
                            string? idStr = context.Principal == null ? null : context.Principal.FindFirstValue(ClaimTypes.NameIdentifier);
                            int userId;
                            if (!int.TryParse(idStr, out userId))
                            {
                                context.RejectPrincipal();
                                return Task.CompletedTask;
                            }

                            using (NpgsqlConnection conn = Db.OpenConnection(builder.Configuration))
                            {
                                bool active = false;
                                using (NpgsqlCommand cmd = new NpgsqlCommand("SELECT is_active FROM APP_USER WHERE user_id = @id", conn))
                                {
                                    Db.AddParam(cmd, "id", userId);
                                    object? res = cmd.ExecuteScalar();
                                    if (res is bool)
                                    {
                                        active = (bool)res;
                                    }
                                }

                                if (!active)
                                {
                                    context.RejectPrincipal();
                                    return context.HttpContext.SignOutAsync(CookieAuthenticationDefaults.AuthenticationScheme);
                                }

                                string role = AuthService.GetUserRole(conn, userId);
                                string? currentRole = context.Principal == null ? null : context.Principal.FindFirstValue(ClaimTypes.Role);
                                if (currentRole != role)
                                {
                                    context.RejectPrincipal();
                                    return context.HttpContext.SignOutAsync(CookieAuthenticationDefaults.AuthenticationScheme);
                                }
                            }
                            return Task.CompletedTask;
                        }
                    };
                });

            builder.Services.AddAuthorization();

            WebApplication app = builder.Build();

            app.UseForwardedHeaders(new ForwardedHeadersOptions
            {
                ForwardedHeaders = ForwardedHeaders.XForwardedFor | ForwardedHeaders.XForwardedProto
            });

            string[] staticCandidates = new string[]
            {
                Path.GetFullPath(Path.Combine(app.Environment.ContentRootPath, "..", "frontend", "static")),
                Path.Combine(app.Environment.ContentRootPath, "frontend", "static"),
                Path.Combine(app.Environment.ContentRootPath, "wwwroot")
            };

            string staticRoot = staticCandidates[0];
            foreach (string candidate in staticCandidates)
            {
                if (Directory.Exists(candidate))
                {
                    staticRoot = candidate;
                    break;
                }
            }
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
        }
    }
}
