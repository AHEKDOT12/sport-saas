# Data Model

Tenant and SaaS:

- `Organization`
- `OrganizationMember`
- `SubscriptionPlan`
- `OrganizationSubscription`
- `Invitation`
- `AuditLog`

Sports:

- `Sport`
- `OrganizationSport`
- `Branch`
- `Group`
- `Student`
- `AthleteGroupMembership`

Training and activity:

- `TrainingSession`
- `Attendance`
- `PointRule`
- `PointEvent`
- `Achievement`
- `StudentAchievement`
- `ActivityDetectionSettings`
- `ActivityAlert`

Design notes:

- `Student` is the athlete card and can exist without a user account.
- `User` is authentication identity, not the athlete record.
- One athlete can belong to multiple groups through `AthleteGroupMembership`.
- Groups are universal and point to `OrganizationSport`.
- Sport-specific values are stored in `Student.sport_data` and interpreted by sport services.
- Existing judo belts are preserved as judo sport levels; other sports do not use belts.
