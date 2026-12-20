# 04 | המסקנה, הדוח והמפה

**התוצר** — הכונן פותח תקרית ומבין מה נפגע, כמה אנחנו בטוחים ומה עושים עכשיו, גם כשחלק מהמידע חסר.

[לוח הצוות](README.md) · הנחיות לסוכן הקוד: [סוכן](../../backend/app/modules/agent/AGENTS.md) · [מפה](../../backend/app/modules/topology/AGENTS.md) · [אתר](../../frontend/AGENTS.md)

## במילים פשוטות

את/ה בונה את מה שכולם יראו. כונן מתעורר בלילה, פותח את הטלפון ומבין תוך כמה שניות מה נפגע, כמה אנחנו בטוחים ולמי פונים.

היום המסך יודע להציג יפה שלוש תקלות מוכרות מראש. המטרה היא שיעבוד גם עם תקלה חדשה, וכל טענה בו תישען על מדידה.

**נראה טוב כאשר**

- ״יש חשד לקישור של SW-01. עוד לא ידוע אם מדובר בכבל, באופטיקה או בפורט״.
- לוחצים על טענה ורואים את המדידה שמאחוריה.
- ההמלצה היא פעולה אחת ברורה ולמי פונים.

**לא מתקבל**

- ״הכבל תקול״. אף מדידה לא מוכיחה את זה.
- מסך ריק או ״Loading״ שלא נגמר.
- קו במפה שמבוסס על ניחוש.

## פרומפט להתחלה

מדביקים בשיחה חדשה של סוכן הקוד, מתוך תיקיית הפרויקט. אפשר להמשיך איתו בעברית.

```text
I own "the conclusion, the report and the map" in Relay, from the server to the screen. You write the code, and I review it and try it in the product.

Read AGENTS.md, frontend/AGENTS.md, docs/tasks/04-report.md and backend/app/modules/agent/ (AGENTS.md, rules.py), backend/app/modules/topology/ (AGENTS.md, service.py), backend/app/core/dependencies.py, backend/app/contracts/agent.py, DESIGN.md, frontend/src/features/investigation/Workspace.tsx and tour.jsx.

The result we want:
Someone is woken at night, opens Relay on a phone and understands within seconds what broke, how sure we are and what to do next. Every claim opens the measurement behind it.

Keep in mind:
- A new incident starts with no report, few samples and scenario "unknown". Today the screen crashes or waits forever.
- Never show a number that was not measured. Say "Not measured".
- A suspicion is not a cause. confirmed_cause stays empty.
- tour.jsx is large and was imported, and three of us touch it. Make small changes and do not rewrite it.

How we work:
1. Start with task 4.1 only. Read the server and the screen code it touches. Then tell me in plain Hebrew, in up to five lines, what I will see on the screen and what changes on each side. Wait for my OK.
2. Build one thin path first: contract, server, screen. Add a failing test for the main behaviour before the code that makes it pass.
3. A task is done only when I can see it in the browser. If only one side works, say so and continue.
4. If the page and the code disagree, or a decision is missing, stop and ask. Do not guess.
5. Run `make check`, and `make e2e` if the screen changed. Go over the definition of done line by line and say what you could not check.
6. Give me the exact steps to try it. Do not commit and do not start the next task until I say so.
```

## המשימות

**מה כבר עובד** — המפה, הדוח והורדת הדוח עובדים על שלוש התקלות המוקלטות. החוזים כבר מאפשרים דוח ממתין, דוח חלקי ומדידה חסרה.

**אם הזמן קצר** — עושים את 4.1 עד 4.3. הסיכום להעברת משמרת נשאר כמו היום.

### 4.1 תקרית נפתחת גם בלי נתונים

**מה רואים בסוף** — פותחים תקרית שנוצרה לפני שנייה, ורואים את הכותרת, המפה ו־״Not checked yet״ במקום שגיאה או המתנה.

**בשרת**

- `case_file` ב־`dependencies.py`: כשאין תוצאה שמורה והמדידות מחזירות `Unavailable`, מחזירים `Snapshot` ריק ודוח `pending`.
- `RulesAgent.report` קורא ישירות `gateway["CP-02"]` ו־`samples[4]`. עם תמונה ריקה הוא מחזיר דוח `pending`.
- `topology/service.py` קורא ישירות `hosts[key]`, ‏`facts[key]` ו־`interfaces[n-1]`. לעבור לקריאה בטוחה. רכיב בלי מדידה מקבל `status="unknown"`.

**במסך**

- ב־`Workspace.tsx`, ‏`Review` מחכה לחמישה דברים. להשאיר חובה רק את התקרית, ולהציג שגיאה של בקשה אחת במקום שלה עם **Retry**.
- ב־`tour.jsx`: ‏`steps[stage]`, ‏`current[1]` ו־`steps[4]` מניחים חמישה ממצאים. להוסיף ברירת מחדל ״Not checked yet״. ‏`sampleAt` צריך לעבוד גם בלי דגימות.

**איך מנסים** — עוצרים את מקור המדידות, מפעילים עם `MEASUREMENTS=live`, שולחים `make alert CASE=server` ופותחים את התקרית.

**DoD**

- [ ] תקרית עם `findings: []` ו־`samples: []` נפתחת בלי שגיאה בקונסול. יש לזה בדיקה ב־`relay.spec.ts`.
- [ ] שלוש התקלות המוקלטות נראות כמו קודם.

### 4.2 מפה שמראה רק מה שידוע

**מה רואים בסוף** — רכיב שלא נמדד מופיע באפור עם ״Not measured״, ולא באדום ולא כתקין.

**בשרת**

- רכיב שמופיע ב־`snapshot.missing` מקבל `unknown`. מתג שהפורט שלו נמדד נשאר ידוע גם כשאין לו שכן.
- קישור `lldp` מופיע רק אם דווח. ממשק אחסון מותאם לפי `current_node` ולא לפי מיקום ברשימה. פורט למטה מסומן `down`.
- `test_topology.py` עם תמונה ריקה, חלקית ומלאה.

**במסך**

- ב־`tour.jsx`, ‏`makeNodes` ופתקי המפה מציגים את `unknown` באפור, עם טקסט.
- הצבע של פתק נקבע מהמצב של הרכיב. היום הוא תלוי גם בחיפוש הטקסט ״240 ms״.
- לחיצה על רכיב מציגה את המדידות שלו. קישור שלא דווח לא מצויר.

**איך מנסים** — עוצרים את `make telemetry` ופותחים תקרית חדשה. אחר כך מריצים `start port` ומשווים.

**DoD**

- [ ] שמונת הרכיבים מגיעים מהשרת תמיד. ששת רכיבי המפה מוצגים תמיד, והשרתים מוצגים ב־**Sources & servers**.
- [ ] אין מצב שמסומן רק בצבע.

### 4.3 כל טענה נשענת על מדידה

**מה רואים בסוף** — לוחצים **Evidence** ליד טענה ורואים רכיב, ערך וזמן. אין בדוח מספר שלא נמדד.

**בשרת**

- קובץ חדש `modules/agent/reporting.py` עם `Draft` ו־`build_report(...)`, לפי [נקודות החיבור](README.md#נקודות-חיבור). מפתח 3 קורא לו בסוף החקירה. את החתימה עם גוף פשוט ממזגים עד 10:15.
- תמיד חמישה ממצאים לפי סדר התחנות. ‏`Finding.result` נלקח מתוצאת הכלי. כלי שלא רץ או מספר שלא מופיע בתוצאה הופכים ל״Not checked״.
- ב־`rules.py`, המספרים 180, 235 ו־5 כתובים בטקסט. לקחת אותם מהמדידות.

**במסך**

- כרטיס הראיות ב־`tour.jsx` מציג רכיב, ערך ושעה. ה־JSON נשאר מאחורי פתיחה.
- ממצא שלא נבדק נראה שונה מממצא תקין, וכתוב מה חסר.

**איך מנסים** — פותחים **Report** בתקלת רשת, ומשווים כל מספר למסך **Compare samples**.

**DoD**

- [ ] תקרית עם כתיבה של 310 מילישניות מציגה 310 בכל מקום.
- [ ] בדיקה מוכיחה שהמודל לא יכול להכניס מספר שלא נמדד.

### 4.4 כמה בטוחים ולמי פונים

**מה רואים בסוף** — בראש הדוח כתוב מה חשוד, מה עוד לא ידוע, מה עושים עכשיו ואיזה צוות מטפל.

**בשרת**

- הסיווג נקבע מהראיות ולא מ־`incident.scenario`. להוסיף ל־`Report` שדות אופציונליים `owner` ו־`next_check`.
- כשהראיות לא מספיקות הסיווג נשאר `unknown`, ולא מציעים צוות. תקלת פורט נשארת `unknown` עם ממצא ״פורט למטה״. ‏`recovery` מתבסס על `marks.recovery_s`, ואם הוא ריק כתוב שההתאוששות לא נצפתה.

**במסך**

- ב־`tour.jsx`, המשתנים `ha` ו־`server` נקבעים מ־`incident.scenario`. להחליף ל־`report.scenario`. ‏`unknown` מוצג כ־״Cause not identified yet״.
- הצוות, הבדיקה הבאה וההפניה ״Check … first״ מגיעים מהדוח. היום הם כתובים במסך. לעדכן גם את הדוח שמורידים.

**איך מנסים** — פותחים תקלת רשת, תקלת שרת ותקרית שלא סווגה, ומבקשים מחבר לומר מה הוא היה עושה.

**DoD**

- [ ] בתקלת רשת מוצג צוות רשת, ובתקלת שרת צוות שרתים. בתקרית לא מסווגת לא מוצג צוות.
- [ ] `confirmed_cause` נשאר ריק, וכתוב שהסיבה לא אושרה.

### 4.5 דוח חלקי ושמירה

**מה רואים בסוף** — גם חקירה שנעצרה נותנת דוח שימושי, והוא נשאר זהה מחר.

**בשרת**

- `build_report` מחזיר `partial` עם `missing` במשפטים קריאים, למשל ״האחסון לא ענה״.
- בדיקה שמוודאת שהדוח, המדידות והמפה זהים אחרי אתחול של Relay ואיפוס של מקור המדידות.

**במסך**

- **Report** נפתח גם במצב חלקי, ומציג בראשו מה לא נבדק. היום הוא חסום כשהחקירה נכשלה.
- חמישה מצבים נראים שונה: ממתין, רץ, חלקי, הושלם ונכשל. לבדוק ב־390 וב־1440 פיקסלים.

**איך מנסים** — עוצרים מדידות באמצע חקירה, פותחים **Report**, מאתחלים את Relay ופותחים שוב.

**DoD**

- [ ] אדם שלא מכיר את המוצר אומר נכון מה המצב בכל אחד מהמסכים.
- [ ] בדיקת דפדפן פותחת דוח `partial` עם רכיב חסר ושלוש דגימות.
