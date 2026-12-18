using System;
using System.Collections.Generic;
using System.IO;
using Microsoft.Extensions.Configuration;
using Npgsql;

namespace OpportunityAccess.Data
{
    public static class Db
    {
        public static readonly string[] AllTables = new string[]
        {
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
            "APP_USER"
        };

        public static void LoadEnv()
        {
            string[] candidates = new string[]
            {
                Path.Combine(Directory.GetCurrentDirectory(), ".env"),
                Path.GetFullPath(Path.Combine(Directory.GetCurrentDirectory(), "..", ".env")),
                Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "..", ".env"))
            };

            foreach (string path in candidates)
            {
                if (!File.Exists(path))
                {
                    continue;
                }

                foreach (string rawLine in File.ReadAllLines(path))
                {
                    string line = rawLine.Trim();
                    if (string.IsNullOrEmpty(line) || line.StartsWith("#") || !line.Contains("="))
                    {
                        continue;
                    }

                    int idx = line.IndexOf('=');
                    string key = line.Substring(0, idx).Trim();
                    string val = line.Substring(idx + 1).Trim().Trim('"', '\'');
                    if (!string.IsNullOrEmpty(key) && string.IsNullOrEmpty(Environment.GetEnvironmentVariable(key)))
                    {
                        Environment.SetEnvironmentVariable(key, val);
                    }
                }
                break;
            }
        }

        public static string GetConnectionString(IConfiguration? config)
        {
            string? url = Environment.GetEnvironmentVariable("DATABASE_URL");
            if (string.IsNullOrWhiteSpace(url) && config != null)
            {
                url = config.GetConnectionString("Default");
            }

            if (!string.IsNullOrWhiteSpace(url))
            {
                if (url.StartsWith("postgres://", StringComparison.OrdinalIgnoreCase) ||
                    url.StartsWith("postgresql://", StringComparison.OrdinalIgnoreCase))
                {
                    Uri uri = new Uri(url);
                    string[] userInfo = uri.UserInfo.Split(':', 2);
                    NpgsqlConnectionStringBuilder builder = new NpgsqlConnectionStringBuilder();
                    builder.Host = uri.Host;
                    builder.Port = uri.Port > 0 ? uri.Port : 5432;
                    builder.Database = uri.AbsolutePath.TrimStart('/');
                    builder.Username = Uri.UnescapeDataString(userInfo[0]);
                    builder.Password = userInfo.Length > 1 ? Uri.UnescapeDataString(userInfo[1]) : "";
                    return builder.ConnectionString;
                }
                return url;
            }

            int port = 5432;
            int.TryParse(Environment.GetEnvironmentVariable("PGPORT"), out port);
            if (port <= 0)
            {
                port = 5432;
            }

            NpgsqlConnectionStringBuilder csb = new NpgsqlConnectionStringBuilder();
            csb.Host = Environment.GetEnvironmentVariable("PGHOST") ?? "localhost";
            csb.Port = port;
            csb.Database = Environment.GetEnvironmentVariable("PGDATABASE") ?? "opportunity_access";
            csb.Username = Environment.GetEnvironmentVariable("PGUSER") ?? "postgres";
            csb.Password = Environment.GetEnvironmentVariable("PGPASSWORD") ?? "";
            return csb.ConnectionString;
        }

        public static NpgsqlConnection OpenConnection(IConfiguration? config)
        {
            NpgsqlConnection conn = new NpgsqlConnection(GetConnectionString(config));
            conn.Open();
            return conn;
        }

        public static string FindSchemaPath()
        {
            string[] candidates = new string[]
            {
                Path.Combine(Directory.GetCurrentDirectory(), "schema.sql"),
                Path.GetFullPath(Path.Combine(Directory.GetCurrentDirectory(), "..", "schema.sql")),
                Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "..", "schema.sql"))
            };

            foreach (string path in candidates)
            {
                if (File.Exists(path))
                {
                    return path;
                }
            }

            throw new FileNotFoundException("Could not locate schema.sql.");
        }

        public static void InitDatabase(IConfiguration? config)
        {
            string schemaSql = File.ReadAllText(FindSchemaPath());
            using (NpgsqlConnection conn = OpenConnection(config))
            using (NpgsqlTransaction tx = conn.BeginTransaction())
            {
                string dropList = string.Join(", ", AllTables);
                using (NpgsqlCommand dropCmd = new NpgsqlCommand("DROP TABLE IF EXISTS " + dropList + " CASCADE;", conn, tx))
                {
                    dropCmd.ExecuteNonQuery();
                }

                using (NpgsqlCommand createCmd = new NpgsqlCommand(schemaSql, conn, tx))
                {
                    createCmd.ExecuteNonQuery();
                }

                tx.Commit();
            }
        }

        public static void AddParam(NpgsqlCommand cmd, string name, object? value)
        {
            cmd.Parameters.AddWithValue(name, value == null ? DBNull.Value : value);
        }

        public static DateOnly LocalToday()
        {
            return DateOnly.FromDateTime(DateTime.Now);
        }

        public static DateTime LocalNow()
        {
            return DateTime.Now;
        }
    }
}
