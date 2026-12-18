using System;
using System.Collections.Generic;
using Microsoft.AspNetCore.Identity;
using Microsoft.Extensions.Configuration;
using Npgsql;

namespace OpportunityAccess.Data
{
    public static class Seeder
    {
        private static readonly string[] Interests = new string[]
        {
            "Computer Science", "Engineering", "Mathematics", "Physics", "Chemistry",
            "Biology", "Business", "Economics", "Debate", "Politics",
            "Arts", "Media", "Writing", "Environmental", "Aerospace"
        };

        private static readonly string[] Categories = new string[]
        {
            "Scholarship", "Internship", "Competition", "Program", "Fellowship", "Grant"
        };

        private static readonly string[] Tracks = new string[]
        {
            "Science", "Math", "Literature", "STEM", "American Diploma", "IGCSE"
        };

        private static readonly string[] Majors = new string[]
        {
            "Computer Science", "Data Science and AI", "Engineering", "Science",
            "Business", "Economics", "Medicine", "Pharmacy",
            "Arts", "Mass Communication", "Political Science", "Other"
        };

        private static readonly string[] Tables = new string[]
        {
            "APP_USER", "ADMIN", "PROVIDER", "TRACK", "MAJOR", "CATEGORY", "INTEREST",
            "STUDENT", "HS_STUDENT", "UG_STUDENT", "OPPORTUNITY", "HS_OPPORTUNITY",
            "UG_OPPORTUNITY", "HS_OPPORTUNITY_TRACK", "UG_OPPORTUNITY_MAJOR",
            "STUDENT_INTEREST", "OPPORTUNITY_INTEREST", "SAVED_OPPORTUNITY",
            "OPPORTUNITY_VIEW", "LINK_VISIT"
        };

        private static readonly PasswordHasher<object> Hasher = new PasswordHasher<object>();

        private class HsRule
        {
            public int MinG;
            public int MaxG;
            public decimal? MinS;
            public string[] Tracks;

            public HsRule(int minG, int maxG, decimal? minS, string[] tracks)
            {
                MinG = minG;
                MaxG = maxG;
                MinS = minS;
                Tracks = tracks;
            }
        }

        private class UgRule
        {
            public int MinY;
            public int MaxY;
            public decimal? MinGpa;
            public string[] Majors;

            public UgRule(int minY, int maxY, decimal? minGpa, string[] majors)
            {
                MinY = minY;
                MaxY = maxY;
                MinGpa = minGpa;
                Majors = majors;
            }
        }

        private class OppSeed
        {
            public string Title;
            public string Description;
            public int Days;
            public string Url;
            public string? Gender;
            public string? Nationality;
            public int PostedBy;
            public string Category;
            public string[] Interests;
            public HsRule? Hs;
            public UgRule? Ug;
            public bool SaveForDemo;

            public OppSeed(
                string title,
                string description,
                int days,
                string url,
                string? gender,
                string? nationality,
                int postedBy,
                string category,
                string[] interests,
                HsRule? hs,
                UgRule? ug,
                bool saveForDemo = false)
            {
                Title = title;
                Description = description;
                Days = days;
                Url = url;
                Gender = gender;
                Nationality = nationality;
                PostedBy = postedBy;
                Category = category;
                Interests = interests;
                Hs = hs;
                Ug = ug;
                SaveForDemo = saveForDemo;
            }
        }

        private static Dictionary<string, int> SeedLookup(NpgsqlConnection conn, NpgsqlTransaction tx, string table, string idCol, string[] names)
        {
            Dictionary<string, int> ids = new Dictionary<string, int>();
            foreach (string name in names)
            {
                string sql = "INSERT INTO " + table + " (name) VALUES (@name) RETURNING " + idCol;
                using (NpgsqlCommand cmd = new NpgsqlCommand(sql, conn, tx))
                {
                    Db.AddParam(cmd, "name", name);
                    ids[name] = Convert.ToInt32(cmd.ExecuteScalar());
                }
            }
            return ids;
        }

        private static int CreateUser(NpgsqlConnection conn, NpgsqlTransaction tx, string username, string email, string password)
        {
            string hash = Hasher.HashPassword(new object(), password);
            string sql = "INSERT INTO APP_USER (username, email, password_hash, is_active) VALUES (@u, @e, @h, TRUE) RETURNING user_id";
            using (NpgsqlCommand cmd = new NpgsqlCommand(sql, conn, tx))
            {
                Db.AddParam(cmd, "u", username);
                Db.AddParam(cmd, "e", email);
                Db.AddParam(cmd, "h", hash);
                return Convert.ToInt32(cmd.ExecuteScalar());
            }
        }

        public static void SeedDatabase(IConfiguration? config)
        {
            Db.InitDatabase(config);
            using (NpgsqlConnection conn = Db.OpenConnection(config))
            using (NpgsqlTransaction tx = conn.BeginTransaction())
            {
                Dictionary<string, int> interestIds = SeedLookup(conn, tx, "INTEREST", "interest_id", Interests);
                Dictionary<string, int> categoryIds = SeedLookup(conn, tx, "CATEGORY", "category_id", Categories);
                Dictionary<string, int> trackIds = SeedLookup(conn, tx, "TRACK", "track_id", Tracks);
                Dictionary<string, int> majorIds = SeedLookup(conn, tx, "MAJOR", "major_id", Majors);

                DateTime now = Db.LocalNow();
                DateOnly today = Db.LocalToday();

                // 1 super admin
                int adminId = CreateUser(conn, tx, "admin", "admin@example.com", "Admin123!");
                using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO ADMIN (user_id, created_by) VALUES (@id, NULL)", conn, tx))
                {
                    Db.AddParam(cmd, "id", adminId);
                    cmd.ExecuteNonQuery();
                }

                // 2 approved providers + 1 pending provider
                int prov1Id = CreateUser(conn, tx, "provider1", "provider1@example.com", "Provider123!");
                using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO PROVIDER (user_id, org_name, approval_status, decided_at, reviewed_by) VALUES (@id, @org, 'approved', @dt, @adm)", conn, tx))
                {
                    Db.AddParam(cmd, "id", prov1Id);
                    Db.AddParam(cmd, "org", "TechFuture Foundation");
                    Db.AddParam(cmd, "dt", now);
                    Db.AddParam(cmd, "adm", adminId);
                    cmd.ExecuteNonQuery();
                }

                int prov2Id = CreateUser(conn, tx, "provider2", "provider2@example.com", "Provider123!");
                using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO PROVIDER (user_id, org_name, approval_status, decided_at, reviewed_by) VALUES (@id, @org, 'approved', @dt, @adm)", conn, tx))
                {
                    Db.AddParam(cmd, "id", prov2Id);
                    Db.AddParam(cmd, "org", "Global Scholars Initiative");
                    Db.AddParam(cmd, "dt", now);
                    Db.AddParam(cmd, "adm", adminId);
                    cmd.ExecuteNonQuery();
                }

                int pendId = CreateUser(conn, tx, "pending_provider", "pending@example.com", "Provider123!");
                using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO PROVIDER (user_id, org_name, approval_status) VALUES (@id, @org, 'pending')", conn, tx))
                {
                    Db.AddParam(cmd, "id", pendId);
                    Db.AddParam(cmd, "org", "Horizon Youth Org");
                    cmd.ExecuteNonQuery();
                }

                // 1 high school student
                int hsId = CreateUser(conn, tx, "hs_student", "hs@example.com", "Student123!");
                using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO STUDENT (user_id, gender, nationality, country, city, education_level) VALUES (@id, 'Male', 'Egyptian', NULL, NULL, 'high_school')", conn, tx))
                {
                    Db.AddParam(cmd, "id", hsId);
                    cmd.ExecuteNonQuery();
                }
                using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO HS_STUDENT (user_id, grade_level, school, score_percent, graduation_year, track_id) VALUES (@id, 11, NULL, 94.50, NULL, @tid)", conn, tx))
                {
                    Db.AddParam(cmd, "id", hsId);
                    Db.AddParam(cmd, "tid", trackIds["STEM"]);
                    cmd.ExecuteNonQuery();
                }
                foreach (string iname in new string[] { "Computer Science", "Engineering", "Mathematics", "Physics" })
                {
                    using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO STUDENT_INTEREST (student_id, interest_id) VALUES (@s, @i)", conn, tx))
                    {
                        Db.AddParam(cmd, "s", hsId);
                        Db.AddParam(cmd, "i", interestIds[iname]);
                        cmd.ExecuteNonQuery();
                    }
                }

                // 1 undergraduate student
                int ugId = CreateUser(conn, tx, "ug_student", "ug@example.com", "Student123!");
                using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO STUDENT (user_id, gender, nationality, country, city, education_level) VALUES (@id, 'Female', 'Egyptian', NULL, NULL, 'undergraduate')", conn, tx))
                {
                    Db.AddParam(cmd, "id", ugId);
                    cmd.ExecuteNonQuery();
                }
                using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO UG_STUDENT (user_id, university, gpa, year_of_study, major_id) VALUES (@id, NULL, 3.65, 2, @mid)", conn, tx))
                {
                    Db.AddParam(cmd, "id", ugId);
                    Db.AddParam(cmd, "mid", majorIds["Computer Science"]);
                    cmd.ExecuteNonQuery();
                }
                foreach (string iname in new string[] { "Computer Science", "Business", "Economics", "Environmental" })
                {
                    using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO STUDENT_INTEREST (student_id, interest_id) VALUES (@s, @i)", conn, tx))
                    {
                        Db.AddParam(cmd, "s", ugId);
                        Db.AddParam(cmd, "i", interestIds[iname]);
                        cmd.ExecuteNonQuery();
                    }
                }

                string[] noStrings = new string[0];
                List<OppSeed> list = new List<OppSeed>
                {
                    new OppSeed("Nile STEM Youth Coding Bootcamp", "Intensive 4-week algorithms and Python bootcamp for Egyptian high school students.", 5, "https://example.com/nile-stem-bootcamp", null, "Egyptian", prov1Id, "Program", new string[]{"Computer Science","Mathematics","Engineering"}, new HsRule(10,12,85m,new string[]{"STEM","Math","Science"}), null),
                    new OppSeed("Women in Tech Undergraduate Fellowship", "Mentorship and project funding for female undergraduates in computing and AI.", 7, "https://example.com/women-tech-fellowship", "Female", null, prov1Id, "Fellowship", new string[]{"Computer Science","Engineering"}, null, new UgRule(1,4,3.20m,new string[]{"Computer Science","Data Science and AI","Engineering"})),
                    new OppSeed("Cairo FinTech & Economics Case Challenge", "Team-based financial modeling and policy competition hosted in Cairo.", 10, "https://example.com/cairo-fintech-challenge", null, "Egyptian", prov2Id, "Competition", new string[]{"Business","Economics","Computer Science"}, null, new UgRule(1,4,3.00m,new string[]{"Computer Science","Business","Economics"})),
                    new OppSeed("Arab Youth Physics Olympiad Prep", "Online problem-solving seminar preparing high school students for international physics contests.", 12, "https://example.com/arab-physics-prep", null, null, adminId, "Program", new string[]{"Physics","Mathematics"}, new HsRule(10,12,90m,noStrings), null),
                    new OppSeed("Red Sea Green Energy Research Grant", "Micro-grants up to $2,000 for student-led renewable energy and sustainability prototypes.", 14, "https://example.com/red-sea-green-grant", null, null, prov2Id, "Grant", new string[]{"Environmental","Engineering","Physics"}, new HsRule(11,12,80m,noStrings), new UgRule(1,5,2.80m,noStrings)),
                    new OppSeed("NextGen Aerospace Engineering Camp", "Hands-on rocketry, CAD design, and propulsion workshop for high schoolers.", 18, "https://example.com/nextgen-aerospace", null, null, prov1Id, "Program", new string[]{"Aerospace","Engineering","Physics"}, new HsRule(10,12,88m,new string[]{"STEM","Science","IGCSE"}), null),
                    new OppSeed("Software Engineering Summer Internship", "Paid 10-week backend and systems engineering internship for university students.", 20, "https://example.com/swe-summer-internship", null, null, prov1Id, "Internship", new string[]{"Computer Science","Engineering"}, null, new UgRule(2,4,3.00m,new string[]{"Computer Science","Data Science and AI","Engineering"})),
                    new OppSeed("Middle East Debate & Public Policy Forum", "Annual parliamentary debate tournament and diplomacy workshop for youth.", 22, "https://example.com/me-debate-forum", null, null, prov2Id, "Competition", new string[]{"Debate","Politics","Writing"}, new HsRule(10,12,null,noStrings), new UgRule(1,4,null,noStrings)),
                    new OppSeed("Saudi Vision AI Undergraduate Scholarship", "Tuition scholarship for Saudi undergraduates specializing in AI and machine learning.", 25, "https://example.com/saudi-vision-ai", null, "Saudi", prov2Id, "Scholarship", new string[]{"Computer Science","Mathematics"}, null, new UgRule(1,4,3.50m,new string[]{"Computer Science","Data Science and AI"})),
                    new OppSeed("Junior Biomedical Sciences Symposium", "Research presentation track and lab shadowing for aspiring medicine and biology students.", 27, "https://example.com/biomed-symposium", null, null, prov2Id, "Program", new string[]{"Biology","Chemistry"}, new HsRule(11,12,92m,new string[]{"Science","STEM"}), new UgRule(1,3,3.30m,new string[]{"Medicine","Pharmacy","Science"})),
                    new OppSeed("Senior Graduation Honors Fellowship", "Capstone research stipend exclusively for final-year undergraduate students.", 30, "https://example.com/senior-honors-fellowship", null, null, adminId, "Fellowship", new string[]{"Computer Science","Mathematics","Physics"}, null, new UgRule(4,5,3.70m,noStrings)),
                    new OppSeed("Digital Journalism & Media Storytelling Lab", "Multimedia reporting, podcasting, and editorial writing mentorship.", 32, "https://example.com/media-storytelling-lab", null, null, prov2Id, "Internship", new string[]{"Media","Writing","Arts"}, null, new UgRule(1,4,2.50m,new string[]{"Mass Communication","Arts","Political Science"})),
                    new OppSeed("IGCSE & American Diploma Math Challenge", "Regional high school mathematics competition for international curriculum students.", 35, "https://example.com/intl-math-challenge", null, null, prov1Id, "Competition", new string[]{"Mathematics","Computer Science"}, new HsRule(10,12,85m,new string[]{"IGCSE","American Diploma"}), null),
                    new OppSeed("Clean Water Chemistry Innovation Grant", "Seed funding for chemical engineering and water purification student teams.", 38, "https://example.com/clean-water-grant", null, null, prov1Id, "Grant", new string[]{"Chemistry","Environmental","Engineering"}, new HsRule(10,12,null,noStrings), new UgRule(1,5,null,noStrings)),
                    new OppSeed("Young Men Leadership & Civic Tech Academy", "Summer civic innovation and leadership accelerator for male students.", 40, "https://example.com/civic-tech-academy", "Male", "Egyptian", adminId, "Program", new string[]{"Computer Science","Politics","Business"}, new HsRule(11,12,80m,noStrings), new UgRule(1,3,3.00m,noStrings)),
                    new OppSeed("Creative Arts & Design Portfolio Scholarship", "Merit scholarship supporting visual arts, design, and creative writing talent.", 45, "https://example.com/creative-arts-scholarship", null, null, prov2Id, "Scholarship", new string[]{"Arts","Writing","Media"}, new HsRule(10,12,null,noStrings), new UgRule(1,4,null,noStrings)),
                    new OppSeed("High School Robotics & Embedded Systems Grant", "Hardware kits and competition sponsorship for high school robotics clubs.", 48, "https://example.com/hs-robotics-grant", null, null, prov1Id, "Grant", new string[]{"Engineering","Computer Science","Physics"}, new HsRule(10,12,85m,new string[]{"STEM","Math"}), null),
                    new OppSeed("Climate Economics Policy Internship", "Part-time research internship analyzing green transition policies in MENA.", 52, "https://example.com/climate-economics-intern", null, null, prov2Id, "Internship", new string[]{"Environmental","Economics","Politics"}, null, new UgRule(2,4,3.20m,new string[]{"Economics","Political Science","Business","Computer Science"})),
                    new OppSeed("Emirati Space Systems Scholars Program", "Satellite engineering training program for Emirati undergraduate students.", 55, "https://example.com/emirati-space-scholars", null, "Emirati", adminId, "Scholarship", new string[]{"Aerospace","Engineering","Physics"}, null, new UgRule(1,4,3.00m,new string[]{"Engineering","Science","Computer Science"})),
                    new OppSeed("Grade 12 University Bridge Scholarship", "Full first-year tuition award for graduating high school seniors with top grades.", 60, "https://example.com/grade12-bridge", null, "Egyptian", prov2Id, "Scholarship", new string[]{"Computer Science","Engineering","Business"}, new HsRule(12,12,95m,noStrings), null),
                    new OppSeed("Spring Competitive Programming Marathon (Expired)", "Algorithmic programming contest whose registration closed recently.", -7, "https://example.com/spring-cp-marathon", null, null, prov1Id, "Competition", new string[]{"Computer Science","Mathematics"}, new HsRule(10,12,null,noStrings), new UgRule(1,5,null,noStrings), true),
                    new OppSeed("Winter Science & Innovation Expo (Expired)", "Annual science fair for youth projects (application window has ended).", -14, "https://example.com/winter-science-expo", null, null, prov2Id, "Program", new string[]{"Physics","Engineering","Environmental"}, new HsRule(10,12,null,noStrings), new UgRule(1,5,null,noStrings), true)
                };

                string[] themeNames = new string[]
                {
                    "Artificial Intelligence", "Quantum & Photonics", "Clean Energy", "Aerospace Systems",
                    "Biomedical Research", "FinTech & Markets", "Embedded Robotics", "Cybersecurity",
                    "Public Policy & Diplomacy", "Digital Journalism", "Applied Cryptography",
                    "Water & Materials Chemistry", "Creative Design & Storytelling"
                };
                string[][] themeInterests = new string[][]
                {
                    new string[]{"Computer Science","Mathematics"},
                    new string[]{"Physics","Mathematics"},
                    new string[]{"Environmental","Engineering"},
                    new string[]{"Aerospace","Engineering","Physics"},
                    new string[]{"Biology","Chemistry"},
                    new string[]{"Business","Economics","Computer Science"},
                    new string[]{"Engineering","Computer Science"},
                    new string[]{"Computer Science","Engineering"},
                    new string[]{"Politics","Debate","Writing"},
                    new string[]{"Media","Writing","Arts"},
                    new string[]{"Mathematics","Computer Science"},
                    new string[]{"Chemistry","Environmental","Engineering"},
                    new string[]{"Arts","Media","Writing"}
                };
                string[][] themeTracks = new string[][]
                {
                    new string[]{"STEM","Math","American Diploma"},
                    new string[]{"STEM","Science"},
                    new string[]{"STEM","Science","IGCSE"},
                    new string[]{"STEM","Science"},
                    new string[]{"Science","STEM"},
                    new string[]{"Math","American Diploma","IGCSE"},
                    new string[]{"STEM","Math"},
                    new string[]{"STEM","IGCSE","American Diploma"},
                    new string[]{"Literature","American Diploma"},
                    new string[]{"Literature","IGCSE"},
                    new string[]{"Math","STEM"},
                    new string[]{"Science","STEM"},
                    new string[]{"Literature","American Diploma","IGCSE"}
                };
                string[][] themeMajors = new string[][]
                {
                    new string[]{"Computer Science","Data Science and AI"},
                    new string[]{"Science","Engineering"},
                    new string[]{"Engineering","Science"},
                    new string[]{"Engineering","Computer Science"},
                    new string[]{"Medicine","Pharmacy","Science"},
                    new string[]{"Business","Economics","Computer Science"},
                    new string[]{"Engineering","Computer Science"},
                    new string[]{"Computer Science","Data Science and AI"},
                    new string[]{"Political Science","Mass Communication"},
                    new string[]{"Mass Communication","Arts"},
                    new string[]{"Computer Science","Data Science and AI","Science"},
                    new string[]{"Science","Engineering"},
                    new string[]{"Arts","Other"}
                };
                string[] catNames = new string[] { "Scholarship", "Internship", "Competition", "Program", "Fellowship", "Grant" };
                string[] catPatterns = new string[]
                {
                    "Merit tuition scholarship for students focusing on {0}.",
                    "Hands-on industry placement and mentorship in {0}.",
                    "Regional challenge inviting student teams to solve {0} problems.",
                    "Intensive multi-week workshop and seminar series on {0}.",
                    "Research and leadership cohort supporting projects in {0}.",
                    "Project micro-grant funding student prototypes in {0}."
                };

                int[] posters = new int[] { prov1Id, prov2Id, adminId };
                string?[] natPool = new string?[] { null, null, null, "Egyptian", "Saudi", "Emirati", "Jordanian", "Palestinian", "Sudanese", "Syrian" };
                string?[] genderPool = new string?[] { null, null, null, null, "Male", "Female" };

                int idx = 0;
                for (int t = 0; t < themeNames.Length; t++)
                {
                    for (int c = 0; c < catNames.Length; c++)
                    {
                        idx++;
                        string tName = themeNames[t];
                        string catName = catNames[c];
                        string slug = (tName + "-" + catName + "-" + idx).ToLowerInvariant().Replace(" & ", "-").Replace(" ", "-");
                        int mode = idx % 3;
                        HsRule? hs = null;
                        UgRule? ug = null;

                        if (mode == 0 || mode == 1)
                        {
                            int minG = 10 + (idx % 2);
                            decimal? minS = (idx % 2 == 0) ? (80m + (idx % 4) * 4m) : null;
                            string[] pickedTracks = (idx % 3 != 0) ? themeTracks[t] : noStrings;
                            hs = new HsRule(minG, 12, minS, pickedTracks);
                        }
                        if (mode == 0 || mode == 2)
                        {
                            int minY = 1 + (idx % 2);
                            int maxY = (idx % 2 == 0) ? 4 : 5;
                            decimal? minGpa = (idx % 2 == 1) ? Math.Round(2.60m + (idx % 4) * 0.25m, 2) : null;
                            string[] pickedMajors = (idx % 3 != 1) ? themeMajors[t] : noStrings;
                            ug = new UgRule(minY, maxY, minGpa, pickedMajors);
                        }

                        list.Add(new OppSeed(
                            tName + " " + catName + " #" + idx,
                            string.Format(catPatterns[c], tName),
                            4 + idx * 2,
                            "https://example.com/" + slug,
                            genderPool[idx % genderPool.Length],
                            natPool[idx % natPool.Length],
                            posters[idx % posters.Length],
                            catName,
                            themeInterests[t],
                            hs,
                            ug));
                    }
                }

                foreach (OppSeed opp in list)
                {
                    int oppId;
                    string insertOppSql = @"
                        INSERT INTO OPPORTUNITY (
                            title, description, deadline, application_url, status,
                            gender_requirement, nationality_requirement, posted_by, category_id
                        )
                        VALUES (@t, @d, @dl, @u, 'active', @g, @n, @p, @c)
                        RETURNING opportunity_id";
                    using (NpgsqlCommand cmd = new NpgsqlCommand(insertOppSql, conn, tx))
                    {
                        Db.AddParam(cmd, "t", opp.Title);
                        Db.AddParam(cmd, "d", opp.Description);
                        Db.AddParam(cmd, "dl", today.AddDays(opp.Days));
                        Db.AddParam(cmd, "u", opp.Url);
                        Db.AddParam(cmd, "g", opp.Gender);
                        Db.AddParam(cmd, "n", opp.Nationality);
                        Db.AddParam(cmd, "p", opp.PostedBy);
                        Db.AddParam(cmd, "c", categoryIds[opp.Category]);
                        oppId = Convert.ToInt32(cmd.ExecuteScalar());
                    }

                    foreach (string iname in opp.Interests)
                    {
                        using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO OPPORTUNITY_INTEREST (opportunity_id, interest_id) VALUES (@o, @i)", conn, tx))
                        {
                            Db.AddParam(cmd, "o", oppId);
                            Db.AddParam(cmd, "i", interestIds[iname]);
                            cmd.ExecuteNonQuery();
                        }
                    }

                    if (opp.Hs != null)
                    {
                        using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO HS_OPPORTUNITY (opportunity_id, min_grade_level, max_grade_level, min_score_percent) VALUES (@o, @minG, @maxG, @minS)", conn, tx))
                        {
                            Db.AddParam(cmd, "o", oppId);
                            Db.AddParam(cmd, "minG", opp.Hs.MinG);
                            Db.AddParam(cmd, "maxG", opp.Hs.MaxG);
                            Db.AddParam(cmd, "minS", opp.Hs.MinS);
                            cmd.ExecuteNonQuery();
                        }
                        foreach (string tname in opp.Hs.Tracks)
                        {
                            using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO HS_OPPORTUNITY_TRACK (opportunity_id, track_id) VALUES (@o, @t)", conn, tx))
                            {
                                Db.AddParam(cmd, "o", oppId);
                                Db.AddParam(cmd, "t", trackIds[tname]);
                                cmd.ExecuteNonQuery();
                            }
                        }
                    }

                    if (opp.Ug != null)
                    {
                        using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO UG_OPPORTUNITY (opportunity_id, min_year, max_year, min_gpa) VALUES (@o, @minY, @maxY, @minGpa)", conn, tx))
                        {
                            Db.AddParam(cmd, "o", oppId);
                            Db.AddParam(cmd, "minY", opp.Ug.MinY);
                            Db.AddParam(cmd, "maxY", opp.Ug.MaxY);
                            Db.AddParam(cmd, "minGpa", opp.Ug.MinGpa);
                            cmd.ExecuteNonQuery();
                        }
                        foreach (string mname in opp.Ug.Majors)
                        {
                            using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO UG_OPPORTUNITY_MAJOR (opportunity_id, major_id) VALUES (@o, @m)", conn, tx))
                            {
                                Db.AddParam(cmd, "o", oppId);
                                Db.AddParam(cmd, "m", majorIds[mname]);
                                cmd.ExecuteNonQuery();
                            }
                        }
                    }

                    if (opp.SaveForDemo)
                    {
                        using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO SAVED_OPPORTUNITY (student_id, opportunity_id) VALUES (@s, @o)", conn, tx))
                        {
                            Db.AddParam(cmd, "s", hsId);
                            Db.AddParam(cmd, "o", oppId);
                            cmd.ExecuteNonQuery();
                        }
                        using (NpgsqlCommand cmd = new NpgsqlCommand("INSERT INTO SAVED_OPPORTUNITY (student_id, opportunity_id) VALUES (@s, @o)", conn, tx))
                        {
                            Db.AddParam(cmd, "s", ugId);
                            Db.AddParam(cmd, "o", oppId);
                            cmd.ExecuteNonQuery();
                        }
                    }
                }

                tx.Commit();

                Console.WriteLine("PostgreSQL database seeded successfully. Table row counts:");
                foreach (string table in Tables)
                {
                    using (NpgsqlCommand cCmd = new NpgsqlCommand("SELECT COUNT(*) FROM " + table, conn))
                    {
                        Console.WriteLine("  " + table + ": " + cCmd.ExecuteScalar());
                    }
                }
            }
        }
    }
}
