using Microsoft.AspNetCore.Identity;
using Npgsql;

namespace OpportunityAccess.Data;

public static class Seeder
{
    private static readonly string[] Interests =
    {
        "Computer Science", "Engineering", "Mathematics", "Physics", "Chemistry",
        "Biology", "Business", "Economics", "Debate", "Politics",
        "Arts", "Media", "Writing", "Environmental", "Aerospace"
    };

    private static readonly string[] Categories =
    {
        "Scholarship", "Internship", "Competition", "Program", "Fellowship", "Grant"
    };

    private static readonly string[] Tracks =
    {
        "Science", "Math", "Literature", "STEM", "American Diploma", "IGCSE"
    };

    private static readonly string[] Majors =
    {
        "Computer Science", "Data Science and AI", "Engineering", "Science",
        "Business", "Economics", "Medicine", "Pharmacy",
        "Arts", "Mass Communication", "Political Science", "Other"
    };

    private static readonly string[] Tables =
    {
        "APP_USER", "ADMIN", "PROVIDER", "TRACK", "MAJOR", "CATEGORY", "INTEREST",
        "STUDENT", "HS_STUDENT", "UG_STUDENT", "OPPORTUNITY", "HS_OPPORTUNITY",
        "UG_OPPORTUNITY", "HS_OPPORTUNITY_TRACK", "UG_OPPORTUNITY_MAJOR",
        "STUDENT_INTEREST", "OPPORTUNITY_INTEREST", "SAVED_OPPORTUNITY",
        "OPPORTUNITY_VIEW", "LINK_VISIT", "MODERATION_ACTION", "NOTIFICATION"
    };

    private static readonly PasswordHasher<object> Hasher = new();

    private record HsRule(int MinG, int MaxG, decimal? MinS, string[] Tracks);
    private record UgRule(int MinY, int MaxY, decimal? MinGpa, string[] Majors);
    private record OppSeed(
        string Title,
        string Description,
        int Days,
        string Url,
        string? Gender,
        string? Nationality,
        int PostedBy,
        string Category,
        string[] Interests,
        HsRule? Hs,
        UgRule? Ug,
        bool SaveForDemo = false);

    private static Dictionary<string, int> SeedLookup(NpgsqlConnection conn, NpgsqlTransaction tx, string table, string idCol, string[] names)
    {
        var ids = new Dictionary<string, int>();
        foreach (var name in names)
        {
            using var cmd = Db.CreateCommand(conn, $"INSERT INTO {table} (name) VALUES (@name) RETURNING {idCol}", tx, ("name", name));
            ids[name] = Convert.ToInt32(cmd.ExecuteScalar());
        }
        return ids;
    }

    private static int CreateUser(NpgsqlConnection conn, NpgsqlTransaction tx, string username, string email, string password, bool isActive = true)
    {
        var hash = Hasher.HashPassword(null!, password);
        using var cmd = Db.CreateCommand(
            conn,
            "INSERT INTO APP_USER (username, email, password_hash, is_active) VALUES (@u, @e, @h, @a) RETURNING user_id",
            tx,
            ("u", username), ("e", email), ("h", hash), ("a", isActive));
        return Convert.ToInt32(cmd.ExecuteScalar());
    }

    private static void Exec(NpgsqlConnection conn, NpgsqlTransaction tx, string sql, params (string, object?)[] p)
    {
        using var cmd = Db.CreateCommand(conn, sql, tx, p);
        cmd.ExecuteNonQuery();
    }

    public static void SeedDatabase(IConfiguration? config = null)
    {
        Db.InitDatabase(config);
        using var conn = Db.OpenConnection(config);
        using var tx = conn.BeginTransaction();

        var interestIds = SeedLookup(conn, tx, "INTEREST", "interest_id", Interests);
        var categoryIds = SeedLookup(conn, tx, "CATEGORY", "category_id", Categories);
        var trackIds = SeedLookup(conn, tx, "TRACK", "track_id", Tracks);
        var majorIds = SeedLookup(conn, tx, "MAJOR", "major_id", Majors);

        var now = Db.LocalNow();
        var today = Db.LocalToday();

        // 1 super admin
        var adminId = CreateUser(conn, tx, "admin", "admin@example.com", "Admin123!");
        Exec(conn, tx, "INSERT INTO ADMIN (user_id, created_by) VALUES (@id, NULL)", ("id", adminId));

        // 2 approved providers + 1 pending provider
        var prov1Id = CreateUser(conn, tx, "provider1", "provider1@example.com", "Provider123!");
        Exec(conn, tx,
            "INSERT INTO PROVIDER (user_id, org_name, approval_status, decided_at, reviewed_by) VALUES (@id, @org, 'approved', @dt, @adm)",
            ("id", prov1Id), ("org", "TechFuture Foundation"), ("dt", now), ("adm", adminId));

        var prov2Id = CreateUser(conn, tx, "provider2", "provider2@example.com", "Provider123!");
        Exec(conn, tx,
            "INSERT INTO PROVIDER (user_id, org_name, approval_status, decided_at, reviewed_by) VALUES (@id, @org, 'approved', @dt, @adm)",
            ("id", prov2Id), ("org", "Global Scholars Initiative"), ("dt", now), ("adm", adminId));

        var pendId = CreateUser(conn, tx, "pending_provider", "pending@example.com", "Provider123!");
        Exec(conn, tx,
            "INSERT INTO PROVIDER (user_id, org_name, approval_status) VALUES (@id, @org, 'pending')",
            ("id", pendId), ("org", "Horizon Youth Org"));

        // 1 high school student
        var hsId = CreateUser(conn, tx, "hs_student", "hs@example.com", "Student123!");
        Exec(conn, tx,
            "INSERT INTO STUDENT (user_id, gender, nationality, country, city, education_level) VALUES (@id, 'Male', 'Egyptian', NULL, NULL, 'high_school')",
            ("id", hsId));
        Exec(conn, tx,
            "INSERT INTO HS_STUDENT (user_id, grade_level, school, score_percent, graduation_year, track_id) VALUES (@id, 11, NULL, 94.50, NULL, @tid)",
            ("id", hsId), ("tid", trackIds["STEM"]));
        foreach (var iname in new[] { "Computer Science", "Engineering", "Mathematics", "Physics" })
        {
            Exec(conn, tx, "INSERT INTO STUDENT_INTEREST (student_id, interest_id) VALUES (@s, @i)", ("s", hsId), ("i", interestIds[iname]));
        }

        // 1 undergraduate student
        var ugId = CreateUser(conn, tx, "ug_student", "ug@example.com", "Student123!");
        Exec(conn, tx,
            "INSERT INTO STUDENT (user_id, gender, nationality, country, city, education_level) VALUES (@id, 'Female', 'Egyptian', NULL, NULL, 'undergraduate')",
            ("id", ugId));
        Exec(conn, tx,
            "INSERT INTO UG_STUDENT (user_id, university, gpa, year_of_study, major_id) VALUES (@id, NULL, 3.65, 2, @mid)",
            ("id", ugId), ("mid", majorIds["Computer Science"]));
        foreach (var iname in new[] { "Computer Science", "Business", "Economics", "Environmental" })
        {
            Exec(conn, tx, "INSERT INTO STUDENT_INTEREST (student_id, interest_id) VALUES (@s, @i)", ("s", ugId), ("i", interestIds[iname]));
        }

        var list = new List<OppSeed>
        {
            new("Nile STEM Youth Coding Bootcamp", "Intensive 4-week algorithms and Python bootcamp for Egyptian high school students.", 5, "https://example.com/nile-stem-bootcamp", null, "Egyptian", prov1Id, "Program", new[]{"Computer Science","Mathematics","Engineering"}, new HsRule(10,12,85m,new[]{"STEM","Math","Science"}), null),
            new("Women in Tech Undergraduate Fellowship", "Mentorship and project funding for female undergraduates in computing and AI.", 7, "https://example.com/women-tech-fellowship", "Female", null, prov1Id, "Fellowship", new[]{"Computer Science","Engineering"}, null, new UgRule(1,4,3.20m,new[]{"Computer Science","Data Science and AI","Engineering"})),
            new("Cairo FinTech & Economics Case Challenge", "Team-based financial modeling and policy competition hosted in Cairo.", 10, "https://example.com/cairo-fintech-challenge", null, "Egyptian", prov2Id, "Competition", new[]{"Business","Economics","Computer Science"}, null, new UgRule(1,4,3.00m,new[]{"Computer Science","Business","Economics"})),
            new("Arab Youth Physics Olympiad Prep", "Online problem-solving seminar preparing high school students for international physics contests.", 12, "https://example.com/arab-physics-prep", null, null, adminId, "Program", new[]{"Physics","Mathematics"}, new HsRule(10,12,90m,Array.Empty<string>()), null),
            new("Red Sea Green Energy Research Grant", "Micro-grants up to $2,000 for student-led renewable energy and sustainability prototypes.", 14, "https://example.com/red-sea-green-grant", null, null, prov2Id, "Grant", new[]{"Environmental","Engineering","Physics"}, new HsRule(11,12,80m,Array.Empty<string>()), new UgRule(1,5,2.80m,Array.Empty<string>())),
            new("NextGen Aerospace Engineering Camp", "Hands-on rocketry, CAD design, and propulsion workshop for high schoolers.", 18, "https://example.com/nextgen-aerospace", null, null, prov1Id, "Program", new[]{"Aerospace","Engineering","Physics"}, new HsRule(10,12,88m,new[]{"STEM","Science","IGCSE"}), null),
            new("Software Engineering Summer Internship", "Paid 10-week backend and systems engineering internship for university students.", 20, "https://example.com/swe-summer-internship", null, null, prov1Id, "Internship", new[]{"Computer Science","Engineering"}, null, new UgRule(2,4,3.00m,new[]{"Computer Science","Data Science and AI","Engineering"})),
            new("Middle East Debate & Public Policy Forum", "Annual parliamentary debate tournament and diplomacy workshop for youth.", 22, "https://example.com/me-debate-forum", null, null, prov2Id, "Competition", new[]{"Debate","Politics","Writing"}, new HsRule(10,12,null,Array.Empty<string>()), new UgRule(1,4,null,Array.Empty<string>())),
            new("Saudi Vision AI Undergraduate Scholarship", "Tuition scholarship for Saudi undergraduates specializing in AI and machine learning.", 25, "https://example.com/saudi-vision-ai", null, "Saudi", prov2Id, "Scholarship", new[]{"Computer Science","Mathematics"}, null, new UgRule(1,4,3.50m,new[]{"Computer Science","Data Science and AI"})),
            new("Junior Biomedical Sciences Symposium", "Research presentation track and lab shadowing for aspiring medicine and biology students.", 27, "https://example.com/biomed-symposium", null, null, prov2Id, "Program", new[]{"Biology","Chemistry"}, new HsRule(11,12,92m,new[]{"Science","STEM"}), new UgRule(1,3,3.30m,new[]{"Medicine","Pharmacy","Science"})),
            new("Senior Graduation Honors Fellowship", "Capstone research stipend exclusively for final-year undergraduate students.", 30, "https://example.com/senior-honors-fellowship", null, null, adminId, "Fellowship", new[]{"Computer Science","Mathematics","Physics"}, null, new UgRule(4,5,3.70m,Array.Empty<string>())),
            new("Digital Journalism & Media Storytelling Lab", "Multimedia reporting, podcasting, and editorial writing mentorship.", 32, "https://example.com/media-storytelling-lab", null, null, prov2Id, "Internship", new[]{"Media","Writing","Arts"}, null, new UgRule(1,4,2.50m,new[]{"Mass Communication","Arts","Political Science"})),
            new("IGCSE & American Diploma Math Challenge", "Regional high school mathematics competition for international curriculum students.", 35, "https://example.com/intl-math-challenge", null, null, prov1Id, "Competition", new[]{"Mathematics","Computer Science"}, new HsRule(10,12,85m,new[]{"IGCSE","American Diploma"}), null),
            new("Clean Water Chemistry Innovation Grant", "Seed funding for chemical engineering and water purification student teams.", 38, "https://example.com/clean-water-grant", null, null, prov1Id, "Grant", new[]{"Chemistry","Environmental","Engineering"}, new HsRule(10,12,null,Array.Empty<string>()), new UgRule(1,5,null,Array.Empty<string>())),
            new("Young Men Leadership & Civic Tech Academy", "Summer civic innovation and leadership accelerator for male students.", 40, "https://example.com/civic-tech-academy", "Male", "Egyptian", adminId, "Program", new[]{"Computer Science","Politics","Business"}, new HsRule(11,12,80m,Array.Empty<string>()), new UgRule(1,3,3.00m,Array.Empty<string>())),
            new("Creative Arts & Design Portfolio Scholarship", "Merit scholarship supporting visual arts, design, and creative writing talent.", 45, "https://example.com/creative-arts-scholarship", null, null, prov2Id, "Scholarship", new[]{"Arts","Writing","Media"}, new HsRule(10,12,null,Array.Empty<string>()), new UgRule(1,4,null,Array.Empty<string>())),
            new("High School Robotics & Embedded Systems Grant", "Hardware kits and competition sponsorship for high school robotics clubs.", 48, "https://example.com/hs-robotics-grant", null, null, prov1Id, "Grant", new[]{"Engineering","Computer Science","Physics"}, new HsRule(10,12,85m,new[]{"STEM","Math"}), null),
            new("Climate Economics Policy Internship", "Part-time research internship analyzing green transition policies in MENA.", 52, "https://example.com/climate-economics-intern", null, null, prov2Id, "Internship", new[]{"Environmental","Economics","Politics"}, null, new UgRule(2,4,3.20m,new[]{"Economics","Political Science","Business","Computer Science"})),
            new("Emirati Space Systems Scholars Program", "Satellite engineering training program for Emirati undergraduate students.", 55, "https://example.com/emirati-space-scholars", null, "Emirati", adminId, "Scholarship", new[]{"Aerospace","Engineering","Physics"}, null, new UgRule(1,4,3.00m,new[]{"Engineering","Science","Computer Science"})),
            new("Grade 12 University Bridge Scholarship", "Full first-year tuition award for graduating high school seniors with top grades.", 60, "https://example.com/grade12-bridge", null, "Egyptian", prov2Id, "Scholarship", new[]{"Computer Science","Engineering","Business"}, new HsRule(12,12,95m,Array.Empty<string>()), null),
            new("Spring Competitive Programming Marathon (Expired)", "Algorithmic programming contest whose registration closed recently.", -7, "https://example.com/spring-cp-marathon", null, null, prov1Id, "Competition", new[]{"Computer Science","Mathematics"}, new HsRule(10,12,null,Array.Empty<string>()), new UgRule(1,5,null,Array.Empty<string>()), true),
            new("Winter Science & Innovation Expo (Expired)", "Annual science fair for youth projects (application window has ended).", -14, "https://example.com/winter-science-expo", null, null, prov2Id, "Program", new[]{"Physics","Engineering","Environmental"}, new HsRule(10,12,null,Array.Empty<string>()), new UgRule(1,5,null,Array.Empty<string>()), true),
        };

        var themes = new (string Name, string[] Interests, string[] Tracks, string[] Majors)[]
        {
            ("Artificial Intelligence", new[]{"Computer Science","Mathematics"}, new[]{"STEM","Math","American Diploma"}, new[]{"Computer Science","Data Science and AI"}),
            ("Quantum & Photonics", new[]{"Physics","Mathematics"}, new[]{"STEM","Science"}, new[]{"Science","Engineering"}),
            ("Clean Energy", new[]{"Environmental","Engineering"}, new[]{"STEM","Science","IGCSE"}, new[]{"Engineering","Science"}),
            ("Aerospace Systems", new[]{"Aerospace","Engineering","Physics"}, new[]{"STEM","Science"}, new[]{"Engineering","Computer Science"}),
            ("Biomedical Research", new[]{"Biology","Chemistry"}, new[]{"Science","STEM"}, new[]{"Medicine","Pharmacy","Science"}),
            ("FinTech & Markets", new[]{"Business","Economics","Computer Science"}, new[]{"Math","American Diploma","IGCSE"}, new[]{"Business","Economics","Computer Science"}),
            ("Embedded Robotics", new[]{"Engineering","Computer Science"}, new[]{"STEM","Math"}, new[]{"Engineering","Computer Science"}),
            ("Cybersecurity", new[]{"Computer Science","Engineering"}, new[]{"STEM","IGCSE","American Diploma"}, new[]{"Computer Science","Data Science and AI"}),
            ("Public Policy & Diplomacy", new[]{"Politics","Debate","Writing"}, new[]{"Literature","American Diploma"}, new[]{"Political Science","Mass Communication"}),
            ("Digital Journalism", new[]{"Media","Writing","Arts"}, new[]{"Literature","IGCSE"}, new[]{"Mass Communication","Arts"}),
            ("Applied Cryptography", new[]{"Mathematics","Computer Science"}, new[]{"Math","STEM"}, new[]{"Computer Science","Data Science and AI","Science"}),
            ("Water & Materials Chemistry", new[]{"Chemistry","Environmental","Engineering"}, new[]{"Science","STEM"}, new[]{"Science","Engineering"}),
            ("Creative Design & Storytelling", new[]{"Arts","Media","Writing"}, new[]{"Literature","American Diploma","IGCSE"}, new[]{"Arts","Other"}),
        };
        var catTemplates = new (string Cat, string Pattern)[]
        {
            ("Scholarship", "Merit tuition scholarship for students focusing on {0}."),
            ("Internship", "Hands-on industry placement and mentorship in {0}."),
            ("Competition", "Regional challenge inviting student teams to solve {0} problems."),
            ("Program", "Intensive multi-week workshop and seminar series on {0}."),
            ("Fellowship", "Research and leadership cohort supporting projects in {0}."),
            ("Grant", "Project micro-grant funding student prototypes in {0}."),
        };
        var posters = new[] { prov1Id, prov2Id, adminId };
        var natPool = new string?[] { null, null, null, "Egyptian", "Saudi", "Emirati", "Jordanian", "Palestinian", "Sudanese", "Syrian" };
        var genderPool = new string?[] { null, null, null, null, "Male", "Female" };

        int idx = 0;
        foreach (var theme in themes)
        {
            foreach (var (cat, pattern) in catTemplates)
            {
                idx++;
                var slug = $"{theme.Name}-{cat}-{idx}".ToLowerInvariant().Replace(" & ", "-").Replace(" ", "-");
                int mode = idx % 3;
                HsRule? hs = null;
                UgRule? ug = null;

                if (mode is 0 or 1)
                {
                    int minG = 10 + (idx % 2);
                    decimal? minS = idx % 2 == 0 ? 80m + (idx % 4) * 4m : null;
                    var pickedTracks = idx % 3 != 0 ? theme.Tracks : Array.Empty<string>();
                    hs = new HsRule(minG, 12, minS, pickedTracks);
                }
                if (mode is 0 or 2)
                {
                    int minY = 1 + (idx % 2);
                    int maxY = idx % 2 == 0 ? 4 : 5;
                    decimal? minGpa = idx % 2 == 1 ? Math.Round(2.60m + (idx % 4) * 0.25m, 2) : null;
                    var pickedMajors = idx % 3 != 1 ? theme.Majors : Array.Empty<string>();
                    ug = new UgRule(minY, maxY, minGpa, pickedMajors);
                }

                list.Add(new OppSeed(
                    $"{theme.Name} {cat} #{idx}",
                    string.Format(pattern, theme.Name),
                    4 + idx * 2,
                    $"https://example.com/{slug}",
                    genderPool[idx % genderPool.Length],
                    natPool[idx % natPool.Length],
                    posters[idx % posters.Length],
                    cat,
                    theme.Interests,
                    hs,
                    ug));
            }
        }

        foreach (var opp in list)
        {
            using var cmd = Db.CreateCommand(
                conn,
                """
                INSERT INTO OPPORTUNITY (
                    title, description, deadline, application_url, status,
                    gender_requirement, nationality_requirement, posted_by, category_id
                )
                VALUES (@t, @d, @dl, @u, 'active', @g, @n, @p, @c)
                RETURNING opportunity_id
                """,
                tx,
                ("t", opp.Title), ("d", opp.Description), ("dl", today.AddDays(opp.Days)),
                ("u", opp.Url), ("g", opp.Gender), ("n", opp.Nationality),
                ("p", opp.PostedBy), ("c", categoryIds[opp.Category]));
            var oppId = Convert.ToInt32(cmd.ExecuteScalar());

            foreach (var iname in opp.Interests)
                Exec(conn, tx, "INSERT INTO OPPORTUNITY_INTEREST (opportunity_id, interest_id) VALUES (@o, @i)", ("o", oppId), ("i", interestIds[iname]));

            if (opp.Hs is not null)
            {
                Exec(conn, tx,
                    "INSERT INTO HS_OPPORTUNITY (opportunity_id, min_grade_level, max_grade_level, min_score_percent) VALUES (@o, @minG, @maxG, @minS)",
                    ("o", oppId), ("minG", opp.Hs.MinG), ("maxG", opp.Hs.MaxG), ("minS", opp.Hs.MinS));
                foreach (var tname in opp.Hs.Tracks)
                    Exec(conn, tx, "INSERT INTO HS_OPPORTUNITY_TRACK (opportunity_id, track_id) VALUES (@o, @t)", ("o", oppId), ("t", trackIds[tname]));
            }

            if (opp.Ug is not null)
            {
                Exec(conn, tx,
                    "INSERT INTO UG_OPPORTUNITY (opportunity_id, min_year, max_year, min_gpa) VALUES (@o, @minY, @maxY, @minGpa)",
                    ("o", oppId), ("minY", opp.Ug.MinY), ("maxY", opp.Ug.MaxY), ("minGpa", opp.Ug.MinGpa));
                foreach (var mname in opp.Ug.Majors)
                    Exec(conn, tx, "INSERT INTO UG_OPPORTUNITY_MAJOR (opportunity_id, major_id) VALUES (@o, @m)", ("o", oppId), ("m", majorIds[mname]));
            }

            if (opp.SaveForDemo)
            {
                Exec(conn, tx, "INSERT INTO SAVED_OPPORTUNITY (student_id, opportunity_id) VALUES (@s, @o)", ("s", hsId), ("o", oppId));
                Exec(conn, tx, "INSERT INTO SAVED_OPPORTUNITY (student_id, opportunity_id) VALUES (@s, @o)", ("s", ugId), ("o", oppId));
            }
        }

        tx.Commit();

        Console.WriteLine("PostgreSQL database seeded successfully. Table row counts:");
        foreach (var table in Tables)
        {
            using var cCmd = Db.CreateCommand(conn, $"SELECT COUNT(*) FROM {table}");
            Console.WriteLine($"  {table}: {cCmd.ExecuteScalar()}");
        }
    }
}
