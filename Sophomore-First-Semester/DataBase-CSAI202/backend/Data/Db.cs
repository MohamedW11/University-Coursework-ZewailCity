using Npgsql;

namespace OpportunityAccess.Data;

public static class Db
{
    public static readonly string[] AllTables =
    {
        "NOTIFICATION",
        "MODERATION_ACTION",
        "LINK_VISIT",
        "OPPORTUNITY_VIEW",
        "SAVED_OPPORTUNITY",
        "OPPORTUNITY_INTEREST",
        "STUDENT_INTEREST",
        "UG_OPPORTUNITY_MAJOR",
        "HS_OPPORTUNITY_TRACK",
        "UG_OPPORTUNITY",
        "HS_OPPORTUNITY",
        "OPPORTUNITY",
        "UG_STUDENT",
        "HS_STUDENT",
        "STUDENT",
        "INTEREST",
        "CATEGORY",
        "MAJOR",
        "TRACK",
        "PROVIDER",
        "ADMIN",
        "APP_USER",
    };

    public static void LoadEnv()
    {
        var candidates = new[]
        {
            Path.Combine(Directory.GetCurrentDirectory(), ".env"),
            Path.GetFullPath(Path.Combine(Directory.GetCurrentDirectory(), "..", ".env")),
            Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "..", ".env")),
        };

        foreach (var path in candidates)
        {
            if (!File.Exists(path)) continue;
            foreach (var raw in File.ReadAllLines(path))
            {
                var line = raw.Trim();
                if (string.IsNullOrEmpty(line) || line.StartsWith('#') || !line.Contains('='))
                    continue;
                var idx = line.IndexOf('=');
                var key = line[..idx].Trim();
                var val = line[(idx + 1)..].Trim().Trim('"', '\'');
                if (!string.IsNullOrEmpty(key) && string.IsNullOrEmpty(Environment.GetEnvironmentVariable(key)))
                    Environment.SetEnvironmentVariable(key, val);
            }
            break;
        }
    }

    public static string GetConnectionString(IConfiguration? config = null)
    {
        var url = Environment.GetEnvironmentVariable("DATABASE_URL")
                  ?? config?.GetConnectionString("Default");

        if (!string.IsNullOrWhiteSpace(url))
        {
            if (url.StartsWith("postgres://", StringComparison.OrdinalIgnoreCase) ||
                url.StartsWith("postgresql://", StringComparison.OrdinalIgnoreCase))
            {
                var uri = new Uri(url);
                var userInfo = uri.UserInfo.Split(':', 2);
                var builder = new NpgsqlConnectionStringBuilder
                {
                    Host = uri.Host,
                    Port = uri.Port > 0 ? uri.Port : 5432,
                    Database = uri.AbsolutePath.TrimStart('/'),
                    Username = Uri.UnescapeDataString(userInfo[0]),
                    Password = userInfo.Length > 1 ? Uri.UnescapeDataString(userInfo[1]) : "",
                };
                return builder.ConnectionString;
            }
            return url;
        }

        var csb = new NpgsqlConnectionStringBuilder
        {
            Host = Environment.GetEnvironmentVariable("PGHOST") ?? "localhost",
            Port = int.TryParse(Environment.GetEnvironmentVariable("PGPORT"), out var p) ? p : 5432,
            Database = Environment.GetEnvironmentVariable("PGDATABASE") ?? "opportunity_access",
            Username = Environment.GetEnvironmentVariable("PGUSER") ?? "postgres",
            Password = Environment.GetEnvironmentVariable("PGPASSWORD") ?? "",
        };
        return csb.ConnectionString;
    }

    public static NpgsqlConnection OpenConnection(IConfiguration? config = null)
    {
        var conn = new NpgsqlConnection(GetConnectionString(config));
        conn.Open();
        return conn;
    }

    public static string FindSchemaPath()
    {
        var candidates = new[]
        {
            Path.Combine(Directory.GetCurrentDirectory(), "schema.sql"),
            Path.GetFullPath(Path.Combine(Directory.GetCurrentDirectory(), "..", "schema.sql")),
            Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "..", "schema.sql")),
        };
        foreach (var path in candidates)
        {
            if (File.Exists(path)) return path;
        }
        throw new FileNotFoundException("Could not locate schema.sql.");
    }

    public static void InitDatabase(IConfiguration? config = null)
    {
        var schemaSql = File.ReadAllText(FindSchemaPath());
        using var conn = OpenConnection(config);
        using var tx = conn.BeginTransaction();
        using var dropCmd = new NpgsqlCommand(
            $"DROP TABLE IF EXISTS {string.Join(", ", AllTables)} CASCADE;", conn, tx);
        dropCmd.ExecuteNonQuery();

        using var createCmd = new NpgsqlCommand(schemaSql, conn, tx);
        createCmd.ExecuteNonQuery();
        tx.Commit();
    }

    public static NpgsqlCommand CreateCommand(NpgsqlConnection conn, string sql, NpgsqlTransaction? tx = null, params (string Name, object? Value)[] parameters)
    {
        var cmd = new NpgsqlCommand(sql, conn, tx);
        foreach (var (name, val) in parameters)
        {
            cmd.Parameters.AddWithValue(name, val ?? DBNull.Value);
        }
        return cmd;
    }

    public static DateOnly LocalToday() => DateOnly.FromDateTime(DateTime.Now);

    public static DateTime LocalNow() => DateTime.Now;
}
