# 03 | מסך החקירה

**התוצר** — מסך שמציג חקירה חיה בלי להניח מראש מה התקלה ובלי להציג מספר שלא נמדד.

[לוח הצוות](README.md) · הנחיות לסוכן הקוד: [אתר](../../frontend/AGENTS.md)

## במילים פשוטות

את/ה בונה את מה שכולם יראו. כונן מתעורר בלילה, פותח את הטלפון ומבין תוך כמה שניות שלושה דברים: מה נפגע, כמה אנחנו בטוחים ומה עושים עכשיו.

היום המסך יודע להציג יפה שלוש תקלות מוכרות מראש. המטרה היא שיעבוד גם עם תקלה חדשה, כשהחקירה רק התחילה וחלק מהנתונים חסרים.

**נראה טוב כאשר**

- תקרית חדשה נפתחת מיד, עם מה שידוע, והשאר מתמלא לבד.
- ברור אם רואים בדיקה שרצה עכשיו, תוצאה שמורה או שחזור.
- נתון חסר כתוב במילים ולא נראה כמו תקלה.

**לא מתקבל**

- מסך ריק או ״Loading״ שלא נגמר.
- הערך 0 או 240 כשלא נמדד דבר.
- תשובה מתקרית קודמת שנשארה על המסך.

## פרומפט להתחלה

מדביקים בשיחה חדשה של סוכן הקוד, מתוך תיקיית הפרויקט. הוא באנגלית כמו הקוד. אפשר להמשיך איתו בעברית.

```text
I am building "the investigation screen" in Relay. You write the code, and I review it and try it in the product.

Read these first:
- AGENTS.md
- frontend/AGENTS.md and DESIGN.md
- docs/tasks/03-screen.md (what to build, the technical detail and the definition of done)
- frontend/src/features/investigation/Workspace.tsx, tour.jsx, investigation.jsx and speech.js

The result we want:
Someone is woken at night, opens Relay on a phone and understands within seconds what broke, how sure we are, and what to do next. The screen is useful from the first second, also while the review still runs.

Keep in mind:
- A new incident starts with no report, with few samples and with scenario "unknown". The current screen crashes or waits forever.
- Never show a number that was not measured. Say "Not measured".
- The map, the replay and the chat already work for the three recorded incidents. Do not break them.
- tour.jsx is large and was imported. Make small changes and do not rewrite it.

How we work:
1. Start with task 3.1 only. Read the code it touches, then tell me in plain Hebrew, in up to five lines, what you will change and how I will see that it works. Wait for my OK.
2. Write one failing test for the main behaviour, then the smallest change that makes it pass. Follow the patterns already in the code.
3. If the task page and the code disagree, or a decision is missing, stop and ask. Do not guess.
4. Run `make check`. Then go over the definition of done line by line, and say what you checked and what you could not check.
5. Give me the exact steps to try it myself. Do not commit and do not start the next task until I say so.
```

## משימות ופירוט טכני

**מה כבר עובד** — המפה, הצ׳אט, הדוח, השחזור ועדכוני החקירה עובדים על שלוש התקלות המוקלטות. החוזים מאפשרים מדידה חסרה, דוח ממתין ונקודות זמן ב־`marks`. הרשימות מתרעננות כל 4 שניות, ולכן תקרית חדשה תופיע בהן לבד.

**אם הזמן קצר** — המפה נשארת סטטית בתקרית חיה, והעדכונים מוצגים בצ׳אט וב־**Runs**. משימה 3.1 היא חובה.

### 3.1 המסך נפתח גם כשחסר מידע

- ב־`Workspace.tsx`, ‏`Review` מחכה לחמישה דברים. להשאיר חובה רק את התקרית, ולהעביר ל־`Tour` ערכים ריקים במקום השאר.
- ב־`tour.jsx`: ‏`steps[stage]`, ‏`current[1]` ו־`steps[4][1]` (שורות 535–560, 894 ו־1220) מניחים חמישה ממצאים. להוסיף ממצא ברירת מחדל ״Not checked yet״.
- שגיאה בבקשה אחת מוצגת במקום שלה, עם **Retry**, ולא מסתירה את שאר המסך.
- לפני שיש שרת מתאים, בודקים עם `page.route` של Playwright שמחזיר דוח `pending` ורשימות ריקות.

**DoD**

- [ ] תקרית עם `findings: []` ו־`samples: []` נפתחת בלי שגיאה בקונסול.
- [ ] שלוש התקלות המוקלטות נראות כמו קודם, ו־`make e2e` עובר.

### 3.2 דגימות לפי זמן ולא לפי מיקום

- ב־`investigation.jsx`, הרשימה `phases` בוחרת דגימות 0, 3, 4 ו־7. להחליף בחיפוש לפי `marks.baseline_s`, ‏`warning_s`, ‏`impact_s` ו־`recovery_s`.
- שלב שאין לו זמן לא מופיע בבחירה. `s`, ‏`prev` ו־`baseline` יכולים להיות חסרים.
- ב־`speech.js`, ‏`caption` משתמש ב־`samples[4]` וב־`samples[3]`. להעביר לאותה פונקציית בחירה.
- מספר שגיאות CRC חדשות הוא ההפרש מהדגימה הקודמת. אם הקודמת חסרה או גדולה יותר, מציגים ״Not measured״.

**DoD**

- [ ] בדיקות Vitest עם 0, 1, 3 ו־8 דגימות, ועם ערכי `null`.
- [ ] בתקלות המוקלטות מוצגים אותם מספרים כמו קודם.

### 3.3 בלי מספרים כתובים מראש במסך חי

- `investigationPlan` ב־`activity.jsx` מכיל `240 ms`, ‏`235 ms` ו־`180 new CRC errors`. הוא שייך לשחזור בלבד.
- כפתור השחזור מופיע רק כש־`Report.scenario` מוכר וכל ארבע נקודות הזמן הדרושות קיימות. בתרחיש `ha` אין `warning_s`.
- לחפש מספרים נוספים ב־`speech.js` ובבדיקת הצבע בשורה 756 של `tour.jsx`, שמחפשת את הטקסט ״240 ms״.

**DoD**

- [ ] תקרית חיה עם כתיבה של 310 מילישניות מציגה 310 בכל מקום.
- [ ] לתקרית בלי נתונים מלאים אין כפתור שחזור.

### 3.4 רענון בסיום החקירה

- ב־`stream.ts`, ‏`refresh` מרענן רק את `incidentKeys.case`. להוסיף את `["integrations", "snapshot", id]` ואת `["topology", id]`.
- לייצא את המפתחות מקובצי ה־`queries.ts` במקום לכתוב אותם שוב.

**DoD**

- [ ] כשהחקירה מסתיימת, הדוח, המדידות והמפה מתעדכנים בלי לרענן את הדף.
- [ ] לכל הרצה יש חיבור עדכונים אחד בלבד.

### 3.5 כל מצב נראה ברור

- לקרוא את הסיווג מ־`report.scenario` ולא מ־`incident.scenario`. ‏`unknown` מוצג כ־״Cause not identified yet״, בלי לנחש צוות אחראי.
- מצבים להציג: ממתין, רץ, חלקי עם `report.missing`, הושלם ונכשל. כשל מציע **Run checks**.
- רכיב שמופיע ב־`snapshot.missing` מוצג במפה באפור עם ״Not measured״, לא באדום.
- המקור (`recorded` או `live`) מגיע מ־`/api/integrations`. להחליף איתו את התווית הקבועה ״Lab data״ ב־`AppBar.tsx`.

**DoD**

- [ ] אדם שלא מכיר את המוצר אומר נכון מה המצב בכל אחד מחמשת המסכים.
- [ ] אין מצב שמסומן רק בצבע.

### 3.6 בדיקת דפדפן לתקרית חלקית

- ב־`relay.spec.ts`: לפתוח תקרית עם דוח `partial`, רכיב חסר ושלוש דגימות. לבדוק גם ברוחב 390 פיקסלים.
- להריץ `make demo` בטרמינל אחד ו־`make e2e` בשני.

**DoD**

- [ ] הבדיקה נכשלת אם מחזירים את ההנחה על חמישה ממצאים.
- [ ] אין שגיאות בקונסול במהלך הבדיקה.
