# Judicial simulator: legal review register

**Status: awaiting independent review by a qualified Jordanian legal professional.** This register is an inventory, not legal approval. No reviewer identity, review date, source currency, applicability, article-to-scenario relevance, or court outcome has been verified. All characters, facts, dialogue and documents in the story files are fictional. General practical suggestions are educational, not legal advice. Do not use the simulation as a substitute for professional advice or a judicial decision.

## Employment reference case

| Displayed statement or implication | Location | Required professional review |
| --- | --- | --- |
| Article 61 of Jordan's Labour Law addresses annual leave; the report links to a Ministry of Labour PDF at page 20. | `narrative/laborStory.ts`, report reference | Confirm the article number, exact official text, PDF page, publication/version, amendments and current legal effect. Confirm whether and how the article is relevant to each fictional path. The link is **a proposed reference**, not support for a decision. A web retrieval attempt could not open the exact PDF during this review; access and page accuracy remain unconfirmed. |
| The story concerns an employee requesting annual leave; the response, coverage, records and potential postponement may affect the questions a lawyer would ask. | `narrative/laborStory.ts`, all scenes | Review whether the facts, language and employer/employee perspectives are plausible and whether any implied procedural step could mislead. No simulated choice establishes entitlement or breach. |
| Record, agreement, employment duration, balance and dates may be relevant; documents are suggestions for discussion with a lawyer. | `narrative/laborStory.ts`, `report` and scene `uncertainties` | Confirm completeness and avoid suggesting that the fictional checklist establishes applicable law, evidence requirements or legal deadlines. |
| The court guide's generic descriptions of regular, appellate and specialized courts could be read alongside this case. | `JudicialSimulator.tsx`, `CourtGuide`, `types.ts` | Review the descriptions below and determine whether any guidance should be shown with this specific case. No court or appeal route is assigned by the narrative engine. |

The Ministry's [2019 published Labour Law PDF, page 13](https://www.mol.gov.jo/ebv4.0/root_storage/ar/eb_list_page/%D9%82%D8%A7%D9%86%D9%88%D9%86_%D8%A7%D9%84%D8%B9%D9%85%D9%84_%D9%86%D8%B3%D8%AE%D8%A9_2019.pdf#page=13) is a historical reference indexed by search, not proof of current law. The linked scenario PDF must be separately checked against the current authoritative version. Do not copy either text into an explanation without source, version and relevance review.

## Court-category guide and general interaction

| Displayed statement or implication | Location | Required professional review |
| --- | --- | --- |
| Civil/commercial and other disputes may fall within regular civil jurisdiction, depending on the law. | `types.ts`, `COURTS.regular` | Check terminology, scope, exclusions and appropriate qualifications. |
| Criminal matters involve a prosecution/criminal path depending on the matter. | `types.ts`, `COURTS.criminal` | Check characterization, applicable investigative and court roles and exceptions. |
| Sharia jurisdiction includes personal-status matters involving Muslims under applicable law. | `types.ts`, `COURTS.sharia`; `JudicialSimulator.tsx`, `CourtGuide` | Review party status, subject matter, exceptions, relevant religious/community courts and current legislation. |
| Administrative courts hear matters within statutory administrative jurisdiction. | `types.ts`, `COURTS.administrative`; `JudicialSimulator.tsx`, `CourtGuide` | Review jurisdiction, exclusions, court names, and whether the qualification is sufficient. |
| Magistrate and First Instance courts act at first instance in matters within their respective jurisdiction; First Instance can act as an appellate court in some matters. | `JudicialSimulator.tsx`, `CourtGuide` | Review current rules, relevant cases and exceptions; avoid suggesting a universal pathway. |
| Appeals depend on the decision and law; Cassation is a court of law and not an automatic stage for all cases. | `JudicialSimulator.tsx`, `CourtGuide` | Verify current routes, leave requirements, exceptions and terminology. |
| Specialist courts and chambers exist with law-defined jurisdiction. | `JudicialSimulator.tsx`, `CourtGuide` | Review current list, jurisdiction and any omissions. |
| Search results show recorded verification and legal status. | `JudicialSimulator.tsx`, `EvidenceSearch` | Confirm status wording does not imply independent validation or current effect; candidate search results are not evidence of applicability. |

Reference starting points, not a substitute for a current-law check: [Ministry of Justice legal terminology](https://moj.gov.jo/AR/Pages/مصطلحات_قانونية), [Ministry of Justice Magistrate Courts Law](https://www.moj.gov.jo/EchoBusV3.0/SystemAssets/90374ea3-c4af-4e2d-a47c-6817edcfd582.pdf), and [Chief Justice Department](https://sjd.gov.jo/AR/Pages/نبذة_عن_الدائرة).

## Existing six cases and legacy employment simulator

Each case's `courtExplanation`, `appeal`, `issue`, decisions and consequence text needs review in context, including source currency and whether any user could interpret a practical statement as a legal conclusion. These cases have not been migrated to the scene graph.

| Case file | Claims and assumptions to review |
| --- | --- |
| `cases/labor.ts` | Potential regular-court path for employment disputes, appeal qualifications, annual-leave framing and implications of documentation or refusal. |
| `cases/rent.ts` | Possible regular-court path, legal significance of contract date, notice, service, grounds and appeal qualifications. |
| `cases/civil.ts` | Regular-court path, claim value/type as jurisdiction factors, evidence and appeal qualifications. |
| `cases/criminal.ts` | Report/investigation pathway, possible special jurisdiction, presumption of innocence and appeal qualifications. |
| `cases/family.ts` | Sharia personal-status jurisdiction for Muslims, party/status qualifications, maintenance framing and appeal qualifications. |
| `cases/admin.ts` | Administrative-jurisdiction framing, significance of decision type and notification date, review routes and time-sensitive advice. |
| `cases/commercial.ts` | Regular civil/commercial jurisdiction, possible specialist chambers, contract/delivery evidence and appeal qualifications. |
| `branches.ts` and common decisions | Generic suggestions about documents, consulting an expert and unresolved information; check they do not imply a required procedure or certain result. |

## Reviewer sign-off required before release

Record the reviewer’s name and professional qualification, review date, current official instrument/version, article and page or official URL, scenario and exact statement reviewed, relevance reasoning, limitations and approval or requested correction. No such sign-off exists in this repository. A source-found status alone does not satisfy the required relevance review. Review `components/Simulation.tsx` and `data/scenarios.ts` separately if the existing answer-page simulator is in release scope; they are outside this story workstream.
