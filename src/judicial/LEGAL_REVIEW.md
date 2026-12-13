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

Exact court-guide text requiring the review above (`JudicialSimulator.tsx`, `CourtGuide`):

- «محاكم نظامية بدرجة أولى في قضايا تدخل ضمن اختصاص كل منها، وقد تنظر البداية بصفتها الاستئنافية في بعض الطعون.»
- «تختلف الجهة التي تنظر الطعن بحسب الحكم والقانون. التمييز محكمة قانون وليست مرحلة تلقائية لكل قضية.»
- «يختص بمسائل الأحوال الشخصية للمسلمين وفق القانون، وتختلف الشروط باختلاف الأطراف والموضوع.»
- «توجد محاكم إدارية وجهات متخصصة، ويحدد القانون نطاق اختصاص كل منها. لا نفترض انطباقها على الواقعة دون مراجعة.»

The official-domain references above were located through government sources; the applicable version, effective date, and connection of each statement to a particular case have not been independently established or approved. Confirm link accessibility and current law during professional review.

## Consumer-delivery pilot: all content awaiting review

The pilot at `narrative/pilotStory.ts` presents only fictional events and evidence; it asserts **no article number, legal right, deadline, jurisdiction, or outcome**, and its report states that no legal provision is approved. There is consequently no claimed legal source or established effective date for its hypothetical events. The role and accuracy of any future legal reference remain unverified.

| Exact displayed statement | Location | Source, accessibility and reviewer action |
| --- | --- | --- |
| «هذه قصة تعليمية تجريبية. لا تحسم الوقائع أو أي حق قانوني.» | `pilotStory.ts`, `ending.narrator` | Disclaimer, no legal source asserted. Confirm the caveat is sufficient and appears in every path. |
| «لا يوجد نص قانوني معتمد لهذه القصة؛ راجع مختصاً والمصادر الرسمية.» | `NarrativePlayer.tsx`, missing-reference fallback | No article is asserted. Review whether the wording is clear and whether appropriate official signposting should be added. |
| «الصور تحتاج إلى سياق ومقارنة.» / «وصف الطلب لا يحسم حالة السلعة وحده.» | `pilotStory.ts`, `photos` and `order` | Educational evidence observations, not statements of evidentiary law. Legal reviewer should check for misleading implications. |
| «منظور المندوب يقتصر على ما شاهده.» / «القائمة تساعد في تنظيم الأسئلة ولا تحسم المسؤولية.» | `pilotStory.ts`, `courier` and `notes` | Fictional perspective and learning outcome; review whether either implies a legal evidentiary standard or conclusion. |
| «ناقش المستندات الفعلية مع مختص عند الحاجة.» and the report's document list | `pilotStory.ts`, `ending` and `report.discuss` | General educational suggestion, not a mandatory filing list. Review clarity and whether the list omits key uncertainty. |

For later research only, the [Ministry of Industry and Trade's consumer complaint form](https://mit.gov.jo/EBV4.0/Root_Storage/AR/complaint.pdf) is an official source indexed by web search. It has not been linked to a decision or checked as the current process for this fictional case; applicability, current version and access must be checked by a Jordanian professional before use. No reviewer, date or sign-off exists.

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

## Exact legacy case statements for professional review
The following is a verbatim inventory of the scenario-specific jurisdiction, appeal and decision-consequence text. Sources are candidate references, not approved support. Their currency, accessibility, effective dates and relevance to each statement remain unverified.

### admin.ts
Candidate source: [وزارة العدل: دليل المحاكم](https://www.moj.gov.jo/AR/List/دليل_المحاكم). Official-domain link, not independently checked for accessibility or current version in this pass.
- `courtExplanation`: قد ينظر القضاء الإداري في طعون تدخل في اختصاصه القانوني، لكن صدور قرار عن جهة عامة لا يكفي وحده لحسم الاختصاص.
- `appeal`: تختلف شروط الطعن والمواعيد وفق نوع القرار والقانون الساري. استشر مختصاً سريعاً بشأن الوقائع.
- `consequence`: قد يؤثران في الاختصاص والإجراءات، لكنهما لا يحسمانها وحدهما.
- `consequence`: تحديد الاختصاص يحتاج إلى فحص موضوع القرار والقانون.
- `consequence`: تساعد الوثائق المختص في مراجعة الخيارات والمواعيد.
- `consequence`: قد تكون التواريخ مهمة، لكن المدة المحددة تحتاج إلى تحقق قانوني.

### civil.ts
Candidate source: [وزارة العدل: مصطلحات قانونية](https://moj.gov.jo/AR/Pages/مصطلحات_قانونية). Official-domain link, not independently checked for accessibility or current version in this pass.
- `courtExplanation`: قد تدخل المطالبة ضمن القضاء النظامي الحقوقي. تحديد المحكمة يتوقف على قيمة المطالبة ونوعها والقواعد السارية.
- `appeal`: قد توجد طرق طعن تخضع لشروط ومواعيد تختلف بحسب الحكم والمحكمة.
- `consequence`: يساعد جمعها في عرض الوقائع، ووزن الأدلة يعود للجهة المختصة.
- `consequence`: الرواية ادعاء يحتاج إلى فحص، وليست قراراً قضائياً.
- `consequence`: قد تؤثر طبيعة المطالبة وقيمتها في الاختصاص.
- `consequence`: قد لا يحسم هذا مسار المطالبة.

### commercial.ts
Candidate source: [وزارة العدل: استراتيجية قطاع العدالة](https://moj.gov.jo/ebv4.0/root_storage/en/eb_list_page/justice_sector_strategy.pdf). Official-domain link, not independently checked for accessibility or current version in this pass.
- `courtExplanation`: قد ينظر القضاء النظامي في النزاع التجاري، وقد تختص غرفة متخصصة وفق شروط القانون. لا يمكن تعيين المحكمة دون تفاصيل المطالبة.
- `appeal`: تعتمد طرق الطعن على الجهة والقرار والشروط القانونية السارية.
- `consequence`: يساعد ذلك في فصل الادعاءات عن المستندات، دون حسم مسؤولية أي طرف.
- `consequence`: الفاتورة مستند وليست حكماً.
- `consequence`: توجد غرف متخصصة ضمن نطاق اختصاصها المحدد قانوناً.
- `consequence`: قد يختلف الاختصاص تبعاً للوقائع والقواعد المعمول بها.

### criminal.ts
Candidate source: [وزارة العدل: أصول المحاكمات الجزائية](https://www.moj.gov.jo/EchoBusV3.0/SystemAssets/d0d76f5c-8ad9-4a55-b065-d4748339db40.pdf). Official-domain link, not independently checked for accessibility or current version in this pass.
- `courtExplanation`: قد تبدأ الواقعة ببلاغ وتحقيق بحسب طبيعتها. تحديد المحكمة يعتمد على الوصف القانوني والاختصاص، وقد توجد جهات خاصة في حالات محددة.
- `appeal`: تختلف طرق الطعن باختلاف القرار والمحكمة والصفة، ولا تمر جميع القضايا بالمراحل نفسها.
- `consequence`: يبقى تحديد الوقائع للجهات المختصة، مع احترام قرينة البراءة.
- `consequence`: البلاغ ليس حكماً بالإدانة.
- `consequence`: يساعد ذلك في عرض المعلومات دون الجزم بالقرار.
- `consequence`: تغيير المعلومات يضر بتقييم الوقائع بصورة سليمة.

### family.ts
Candidate source: [دائرة قاضي القضاة: اختصاص القضاء الشرعي](https://sjd.gov.jo/AR/Pages/نبذة_عن_الدائرة). Official-domain link, not independently checked for accessibility or current version in this pass.
- `courtExplanation`: تختص المحاكم الشرعية بمسائل الأحوال الشخصية للمسلمين وفق القانون. يختلف الاختصاص باختلاف الأطراف وطبيعة المسألة.
- `appeal`: تخضع طرق الطعن لشروط قانون أصول المحاكمات الشرعية والقرار المعني؛ تحقق من القواعد النافذة.
- `consequence`: هذه معلومات مهمة لتقييم الاختصاص، مع الحاجة لمراجعة القانون.
- `consequence`: قد تختلف الجهة المختصة باختلاف الأطراف والموضوع.
- `consequence`: يساعد ذلك في عرض الوقائع دون ضمان قرار.
- `consequence`: لا يمكن تحديد نتيجة من مبلغ مفترض وحده.

### labor.ts
Candidate source: [وزارة العمل: القوانين](https://www.mol.gov.jo/EN/List/Laws_En). Official-domain link, not independently checked for accessibility or current version in this pass.
- `courtExplanation`: قد يعرض نزاع العمل على القضاء النظامي، وتحدد المحكمة والإجراءات وفق طبيعة المطالبة والقانون الساري.
- `appeal`: قد تتاح طرق طعن بحسب الحكم والجهة والقانون. تحقق من القواعد والمواعيد السارية.
- `consequence`: يساعد التوثيق في ترتيب الوقائع، ولا يضمن نتيجة.
- `consequence`: لا تكفي هذه الواقعة وحدها لتحديد أثرها على العقد.
- `consequence`: تساعد مراجعة الوقائع في معرفة الخيارات.
- `consequence`: قد يكون غير دقيق أو قديماً ولا يوضح ظروفك.

### rent.ts
Candidate source: [وزارة العدل: دليل المحاكم](https://www.moj.gov.jo/AR/List/دليل_المحاكم). Official-domain link, not independently checked for accessibility or current version in this pass.
- `courtExplanation`: قد يكون النزاع ضمن القضاء النظامي الحقوقي. لا يمكن تحديد المحكمة أو النتيجة دون الوقائع والقانون المنطبق.
- `appeal`: تختلف طرق الطعن وشروطها بحسب القرار والجهة؛ تحقق من القواعد النافذة.
- `consequence`: يساعد ذلك في فهم التاريخ والسبب دون حسم صحة الإشعار.
- `consequence`: الإشعار الافتراضي ليس حكماً قضائياً.
- `consequence`: قد يؤثران في تحديد القانون والإجراءات.
- `consequence`: لا يوضح بمفرده طبيعة النزاع أو النص المنطبق.

All above text requires review in context. Do not infer a jurisdiction, entitlement, procedural requirement, deadline or outcome from an educational suggestion.
