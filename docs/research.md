# Research Notes

Activity Decline Detection currently uses two layers:

1. Explainable rules.
2. Isolation Forest anomaly detection.

The system must not present a fabricated confidence percentage. Rule and ML results are combined as risk signals with explanations, data sufficiency checks and handling for excused or exempt absences.

Dataset exports are anonymized:

- no names;
- no emails;
- no phones;
- no exact birth dates;
- no medical data.

Useful research questions:

- Which alert explanations are most useful to coaches?
- Which sport-specific features reduce false positives?
- How much history is needed before ML signals become stable?
- How often do excused and exempt absences suppress false alerts correctly?
- Which plan limits affect real club workflows?
