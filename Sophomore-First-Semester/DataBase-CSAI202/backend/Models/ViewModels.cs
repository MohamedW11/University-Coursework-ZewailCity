namespace OpportunityAccess.Models;

public record LookupItem(int Id, string Name);

public record TeamMember(string Name, string Id);

public class OpportunityCardVm
{
    public int OpportunityId { get; set; }
    public string Title { get; set; } = "";
    public string Description { get; set; } = "";
    public DateOnly Deadline { get; set; }
    public string CategoryName { get; set; } = "";
    public string PosterName { get; set; } = "";
    public string LevelsLabel { get; set; } = "";
    public string Status { get; set; } = "active";
    public int SharedInterests { get; set; }
    public bool IsSaved { get; set; }
    public bool IsExpired { get; set; }
}

public class OnboardingVm
{
    public int Step { get; set; } = 1;
    public string EducationLevel { get; set; } = "";
    public string Gender { get; set; } = "";
    public string Nationality { get; set; } = "";
    public string GradeLevel { get; set; } = "";
    public string TrackId { get; set; } = "";
    public string ScorePercent { get; set; } = "";
    public string MajorId { get; set; } = "";
    public string YearOfStudy { get; set; } = "";
    public string Gpa { get; set; } = "";
    public List<string> InterestIds { get; set; } = new();
    public List<LookupItem> Tracks { get; set; } = new();
    public List<LookupItem> Majors { get; set; } = new();
    public List<LookupItem> Interests { get; set; } = new();
}

public class OpportunityFormVm
{
    public string Title { get; set; } = "";
    public string Description { get; set; } = "";
    public string Deadline { get; set; } = "";
    public string ApplicationUrl { get; set; } = "";
    public string CategoryId { get; set; } = "";
    public string GenderRequirement { get; set; } = "";
    public string NationalityRequirement { get; set; } = "";
    public List<string> InterestIds { get; set; } = new();
    public List<string> TargetLevels { get; set; } = new();
    public string MinGradeLevel { get; set; } = "";
    public string MaxGradeLevel { get; set; } = "";
    public string MinScorePercent { get; set; } = "";
    public List<string> TrackIds { get; set; } = new();
    public string MinYear { get; set; } = "";
    public string MaxYear { get; set; } = "";
    public string MinGpa { get; set; } = "";
    public List<string> MajorIds { get; set; } = new();

    public List<LookupItem> Categories { get; set; } = new();
    public List<LookupItem> Interests { get; set; } = new();
    public List<LookupItem> Tracks { get; set; } = new();
    public List<LookupItem> Majors { get; set; } = new();
    public string TodayStr { get; set; } = "";
    public string FormAction { get; set; } = "";
    public bool IncludeFormTypeField { get; set; }
}

public class ProviderInfoVm
{
    public int UserId { get; set; }
    public string OrgName { get; set; } = "";
    public string ApprovalStatus { get; set; } = "pending";
    public string? RejectionReason { get; set; }
}

public class PendingProviderVm
{
    public int UserId { get; set; }
    public string OrgName { get; set; } = "";
    public string Username { get; set; } = "";
    public string Email { get; set; } = "";
}

public class AdminDashboardVm
{
    public bool IsSuperAdmin { get; set; }
    public List<PendingProviderVm> PendingProviders { get; set; } = new();
    public OpportunityFormVm OpportunityForm { get; set; } = new();
    public string AdminUsername { get; set; } = "";
    public string AdminEmail { get; set; } = "";
}
