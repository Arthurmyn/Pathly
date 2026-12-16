# Survey record (evidence E7–E11)

Anonymised record of the online questionnaire behind evidence E7–E11 ([evidence.md](evidence.md), Part B) and commission comment K6 ([supervisor_feedback.md](supervisor_feedback.md), 11.3).

| Item | Value | Source |
|---|---|---|
| Tool | Google Forms | Original CSV export (kept by the author, not in the repository) |
| Responses | 30 | Rows of the export |
| Questions | 12: 8 single-choice, 2 with several answers allowed (Q4, Q11), 1 free text (Q10), 1 numeric rating (Q12) | Columns of the export |
| Collection period | 22–23 October 2026 (first response 22 Oct 2026, 19:07; last 23 Oct 2026, 23:18; GMT+5) | Timestamps of the export (8 responses on 22 Oct, 22 on 23 Oct) |
| Anonymised data | [data/survey_responses_anonymised.csv](data/survey_responses_anonymised.csv) | Produced by [data/anonymise_survey.py](data/anonymise_survey.py) |
| Counts and checks | [data/survey_summary.py](data/survey_summary.py) | Recomputes every table below and the PA2 figures from the anonymised file |

## 1. Exact question wording

Copied from the column headers of the export, unchanged. (In the export, Q1 starts with a space; it is omitted here and kept in the CSV.)

| No. | Question |
|---|---|
| Q1 | What is your current educational status? |
| Q2 | Have you ever searched for university programmes or admission requirements? |
| Q3 | Have you ever experienced difficulties that affected your university admission process? |
| Q4 | What difficulties have you experienced when searching for university admission information? |
| Q5 | Have you ever discovered a university's admission requirements too late? |
| Q6 | Have you experienced difficulties with application deadlines or required documents? |
| Q7 | How do you usually check whether you meet a university programme's admission requirements? |
| Q8 | How do you organize your preparation when applying to multiple universities? |
| Q9 | How much time do you typically spend researching and checking admission information for one university programme? |
| Q10 | Could you describe a specific difficulty you experienced during the university admission process? |
| Q11 | Which type of support would be most helpful during the university admission process? |
| Q12 | How useful would a platform that combines these features be for you? |

Q4 and Q11 allowed several answers (Google Forms stores them separated by ";"). Q12 is a numeric rating; the export contains only the values chosen (4 and 5) and **not** the scale labels or end points of the form.

## 2. Respondent profile (Q1)

| Educational status | Respondents | Share |
|---|---|---|
| Bachelor's degree graduate | 11 | 36.7% |
| Undergraduate student | 11 | 36.7% |
| Master's student or graduate | 5 | 16.7% |
| High school student | 2 | 6.7% |
| Doctoral student or graduate | 1 | 3.3% |
| **Total** | **30** | 100% |

The export contains no other personal data (no name, e-mail, age, institution or country column).

## 3. Results per question

Counts from the anonymised export. Answer options that nobody chose do not appear in a Google Forms export, so the tables list only chosen options; the complete option lists of the form are not in the repository. For Q4 and Q11 the shares are of the 30 respondents and do not add up to 100%.

**Q1. What is your current educational status?**

| Answer | Responses | Share of 30 |
|---|---|---|
| Bachelor's degree graduate | 11 | 36.7% |
| Undergraduate student | 11 | 36.7% |
| Master's student or graduate | 5 | 16.7% |
| High school student | 2 | 6.7% |
| Doctoral student or graduate | 1 | 3.3% |

**Q2. Have you ever searched for university programmes or admission requirements?**

| Answer | Responses | Share of 30 |
|---|---|---|
| Yes, I have searched but not applied. | 15 | 50.0% |
| Yes, I have searched and applied. | 14 | 46.7% |
| No, I haven't started yet. | 1 | 3.3% |

**Q3. Have you ever experienced difficulties that affected your university admission process?**

| Answer | Responses | Share of 30 |
|---|---|---|
| Yes, I did not meet one or more admission requirements. | 12 | 40.0% |
| Yes, I experienced other difficulties. | 11 | 36.7% |
| Yes, I missed a deadline or could not prepare the required documents in time. | 5 | 16.7% |
| No, I have not experienced such difficulties. | 2 | 6.7% |

**Q4. What difficulties have you experienced when searching for university admission information?** (several answers allowed)

| Answer | Responses | Share of 30 |
|---|---|---|
| It was difficult to find accurate and up-to-date information. | 13 | 43.3% |
| Admission requirements were unclear or difficult to understand. | 12 | 40.0% |
| Information was scattered across different websites. | 12 | 40.0% |
| I did not know where to look for the information I needed. | 10 | 33.3% |
| I have not experienced these difficulties. | 2 | 6.7% |

**Q5. Have you ever discovered a university's admission requirements too late?**

| Answer | Responses | Share of 30 |
|---|---|---|
| Yes, when I had already started preparing my application. | 9 | 30.0% |
| Yes, I discovered that I did not meet the requirements. | 8 | 26.7% |
| Yes, after the application deadline. | 7 | 23.3% |
| No, I checked the requirements in advance. | 4 | 13.3% |
| I have not selected a specific university yet. | 2 | 6.7% |

**Q6. Have you experienced difficulties with application deadlines or required documents?**

| Answer | Responses | Share of 30 |
|---|---|---|
| It was difficult to track deadlines for multiple universities. | 9 | 30.0% |
| I had difficulty understanding which documents were required. | 7 | 23.3% |
| I started preparing too late. | 5 | 16.7% |
| I did not know the exact application deadlines. | 4 | 13.3% |
| No, I have not experienced these difficulties. | 3 | 10.0% |
| I have not prepared an application yet. | 2 | 6.7% |

**Q7. How do you usually check whether you meet a university programme's admission requirements?**

| Answer | Responses | Share of 30 |
|---|---|---|
| I use online tools or AI assistants. | 12 | 40.0% |
| I review the university's official website myself. | 8 | 26.7% |
| I ask current students, acquaintances, or consultants. | 6 | 20.0% |
| I contact the university's admissions office. | 4 | 13.3% |

**Q8. How do you organize your preparation when applying to multiple universities?**

| Answer | Responses | Share of 30 |
|---|---|---|
| I manually check requirements and deadlines for each university. | 12 | 40.0% |
| I do not have a unified system for organizing my applications. | 5 | 16.7% |
| I use a spreadsheet or task list. | 4 | 13.3% |
| I am applying to only one university or have not started yet. | 3 | 10.0% |
| I use a calendar or notes. | 3 | 10.0% |
| I use a dedicated platform or consultant. | 3 | 10.0% |

**Q9. How much time do you typically spend researching and checking admission information for one university programme?**

| Answer | Responses | Share of 30 |
|---|---|---|
| 30 minutes to 2 hours | 16 | 53.3% |
| 2–5 hours | 8 | 26.7% |
| More than 5 hours | 4 | 13.3% |
| I have not researched a specific programme yet. | 1 | 3.3% |
| Less than 30 minutes | 1 | 3.3% |

**Q10. Could you describe a specific difficulty you experienced during the university admission process?** (free text; 26 of 30 answered; all answers in the export)

**Q11. Which type of support would be most helpful during the university admission process?** (several answers allowed)

| Answer | Responses | Share of 30 |
|---|---|---|
| Reliable information about programmes and scholarships in one place | 18 | 60.0% |
| A personalized admission plan with deadlines | 15 | 50.0% |
| Reminders about documents and next steps | 13 | 43.3% |
| Checking eligibility for university programmes | 11 | 36.7% |
| I do not need additional support | 1 | 3.3% |
| Other | 1 | 3.3% |

**Q12. How useful would a platform that combines these features be for you?**

| Answer | Responses | Share of 30 |
|---|---|---|
| 5 | 23 | 76.7% |
| 4 | 7 | 23.3% |

## 4. Anonymisation

- The timestamp column was removed and the rows were shuffled with a fixed seed, so the order no longer shows submission time; respondents are numbered R01–R30.
- All 30 free-text answers (Q10) were read for names, e-mail addresses, phone numbers, IINs and institutions. One answer consisted only of a first name; it was replaced by "[first name removed]". No other answer was changed.
- All other answers are exactly as exported. The check that the anonymised file equals the original except for these two changes was run on 16 Dec 2026 (29 rows identical, 1 row differing only in the masked answer).

## 5. Limitations

- 30 respondents, a convenience sample collected over two days; results describe this sample and are not generalised to all applicants ([evidence.md](evidence.md), 2.2).
- Not recorded in the export and therefore not in the repository: the form's introduction and consent text, how respondents were recruited, the complete answer options, and the labels of the Q12 scale.
