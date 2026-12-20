# 02 | המדידות

**התוצר** — הכונן רואה מה נמדד בשרתים, במתגים, בשערים ובאחסון ברגע התקלה, לפני התקלה ואחריה.

[לוח הצוות](README.md) · הנחיות לסוכן הקוד: [מדידות](../../backend/app/modules/integrations/AGENTS.md) · [אתר](../../frontend/AGENTS.md)

## במילים פשוטות

את/ה העיניים של המוצר. ארבע מערכות מודדות את אותה תקלה, וכל אחת מדברת בשפה משלה. את/ה אוסף/ת מהן תמונה אחת, ומציג/ה אותה כך שאפשר להשוות שרת איטי לשרת תקין.

זה עניין של תזמון. התקלה נראית לכמה שניות ונעלמת, וההתראה מגיעה קצת אחריה. מי שבודק ״מה המצב עכשיו״ יפספס אותה.

**נראה טוב כאשר**

- רואים זה ליד זה שרת איטי ושרת תקין, מאותו רגע בדיוק.
- אם מערכת אחת לא ענתה, כתוב מי חסרה והשאר מוצגות.
- ברור אם המדידות חיות או מוקלטות.

**לא מתקבל**

- מדידה מרגע אחד שמוצגת ליד מדידה מרגע אחר.
- 0 במקום ״לא נמדד״.
- מספר מתקלה מוקלטת שמופיע בתקלה חיה.

## פרומפט להתחלה

מדביקים בשיחה חדשה של סוכן הקוד, מתוך תיקיית הפרויקט. אפשר להמשיך איתו בעברית.

```text
I own "the measurements" in Relay, from the server to the screen. You write the code, and I review it and try it in the product.

Read AGENTS.md, frontend/AGENTS.md, docs/tasks/02-measurements.md and backend/app/modules/integrations/ (AGENTS.md, recorded.py, service.py), backend/app/contracts/integrations.py, backend/app/core/telemetry.py, frontend/src/features/investigation/investigation.jsx, speech.js and frontend/src/features/integrations/SourcePanel.tsx.

The result we want:
Relay collects what every system measured at the moment of the fault, and the person on call compares before, during and after on the screen.

Keep in mind:
- A slow write is visible in a single sample. Read with at_s, because "now" looks healthy again.
- Missing data is None plus an entry in "missing". On the screen it is "Not measured". It is never zero.
- Connectors translate field names. They do not decide what is wrong.
- The live snapshot must have the same shape as recorded.py, because the map and the rules agent read it.

How we work:
1. Start with task 2.1 only. Read the server and the screen code it touches. Then tell me in plain Hebrew, in up to five lines, what I will see on the screen and what changes on each side. Wait for my OK.
2. Build one thin path first: contract, server, screen. Add a failing test for the main behaviour before the code that makes it pass.
3. A task is done only when I can see it in the browser. If only one side works, say so and continue.
4. If the page and the code disagree, or a decision is missing, stop and ask. Do not guess.
5. Run `make check`, and `make e2e` if the screen changed. Go over the definition of done line by line and say what you could not check.
6. Give me the exact steps to try it. Do not commit and do not start the next task until I say so.
```

## המשימות

**מה כבר עובד** — מדידות מוקלטות, מסך השוואה (**Compare samples**) ומסך מקורות (**Sources & servers**). לקוח המדידות החיות נמצא ב־`core/telemetry.py`.

**אם הזמן קצר** — מחברים חיים לשרתים ולמתגים בלבד. השאר מוצגים כ״Not measured״.

### 2.1 מדידות חיות של שרתים ומתגים

**מה רואים בסוף** — מפעילים תקלת רשת במעבדה, ובמסך ההשוואה מופיעים המספרים שנמדדו עכשיו.

**בשרת**

- `servers.py` קורא `servers_compare_writes`. ‏`write_ms` של SRV-01 הופך ל־`probe_a_ms` ושל SRV-02 ל־`probe_b_ms`. ‏`cpu_pct` ו־`local_wait_ms` הם של SRV-01. כל `data` נשמר ב־`hosts[id]`.
- `cisco.py` קורא `get_nd_fabric_network_analytics` לכל מתג. ‏`crc_total` הופך ל־`sw01_crc` או `sw02_crc`, והתוצאה נשמרת ב־`calls` כי המפה קוראת משם. ‏`get_nd_unified_topology` ממלא את `lldp`.
- `live.py` עם `LiveIntegrations(telemetry)`, מחובר ב־`service.py`. הוא פותח session אחד, קורא כל 30 שניות של זמן מעבדה וממזג ל־`Snapshot`. ‏`telemetry_run_id` הוא `reader.run_id`.
- עד 2.2, ‏`marks` קבועות כמו ב־`recorded.py`, עם תקלה בשנייה 120. שערים ואחסון נכנסים ל־`missing` עד 2.3, ולכן צריך את 4.1.

**במסך**

- ב־`AppBar.tsx`, התווית הקבועה ״Lab data״ מוחלפת ב־**Live** או **Recorded** לפי `GET /api/integrations`.
- **Sources & servers** מציג לכל שרת כתיבה, מעבד והמתנה כשורות קריאות, ולכל מתג שגיאות CRC. ה־JSON נשאר מאחורי פתיחה.

**איך מנסים** — עם `MEASUREMENTS=live` ב־`.env`: ‏`make telemetry`, ‏`start network`, ואז `make dev`. פותחים תקרית (INC-0043, או חדשה מ־`make alert` אחרי 1.1), לוחצים **Run checks** ופותחים את שני המסכים.

**DoD**

- [ ] מוצגים 240 ו־5 מילישניות ו־180 שגיאות חדשות, ממדידה חיה.
- [ ] בתקלת שרת מופיעים 235 המתנה מקומית ו־0 שגיאות.
- [ ] `test_servers.py` ו־`test_cisco.py` עוברים מול `recorded_telemetry`.

### 2.2 מוצאים את רגע התקלה

**מה רואים בסוף** — בורר הזמן במסך ההשוואה מציג את הרגעים שבאמת נמדדו: לפני, אזהרה, תקלה והתאוששות.

**בשרת**

- `observed_at` הוא שעון אמיתי ו־`t_s` הוא זמן המעבדה. מתחילים מהדגימה האחרונה לפני `incident.opened_at` והולכים אחורה.
- חריגה היא כתיבה של 200 מילישניות ומעלה, פורט `down`, או שער שאינו `active` או `standby`. ‏`rising_3` הוא אזהרה בלבד.
- `impact_s` היא החריגה הראשונה ברצף. ‏`recovery_s` היא הדגימה התקינה השלישית אחריה. מה שלא נצפה נשאר ריק. אם ההיסטוריה כבר נמחקה, מחזירים שגיאה ברורה.

**במסך**

- ב־`investigation.jsx`, הרשימה `phases` בוחרת דגימות לפי מיקום 0, 3, 4 ו־7. להחליף בחיפוש לפי `marks`. שלב בלי זמן לא מופיע בבורר.
- ב־`speech.js`, ‏`caption` משתמש ב־`samples[3]` וב־`samples[4]`. להעביר לאותה פונקציית בחירה.

**איך מנסים** — מפעילים תקלה, מחכים דקה, מריצים `make alert` ופותחים **Compare samples**.

**DoD**

- [ ] התראה שנשלחה דקה אחרי התקלה עדיין מציגה את שנייה 120.
- [ ] ארבעת התרחישים מקבלים `impact_s` של 120, 120, 30 ו־30.
- [ ] בדיקות Vitest עם 0, 1, 3 ו־8 דגימות. שלוש התקלות המוקלטות נראות כמו קודם.

### 2.3 אחסון ושערים

**מה רואים בסוף** — רואים שהאחסון תקין בזמן שהכתיבה איטית, ושער הגיבוי למטה בתקלת יתירות.

**בשרת**

- `netapp.py` קורא `get_volume_performance`. ‏`volume_ms` הוא `write_latency_ms` מהשורה שה־`kind` שלה `volume`. ‏`get_lifs` ממלא את `interfaces`.
- `checkpoint.py` קורא `health_summary`. ‏`gateway` נראה כך: `{"CP-01": "active", "CP-02": "standby", "sync": "in_sync"}`. אותם ערכים נכנסים גם לדגימה. סנכרון `unavailable` הוא מדידה אמיתית.

**במסך**

- מסך ההשוואה מציג זמן אחסון ליד זמן כתיבה, וברור שאלה שתי מדידות שונות.
- **Sources & servers** מציג לשער תפקיד וסנכרון, ולאחסון זמן וממשקים. ‏`standby` מוצג כתקין.

**איך מנסים** — מפעילים `start ha`, מריצים `make alert CASE=ha` ופותחים את שני המסכים.

**DoD**

- [ ] CP-02 מוצג `down` בשנייה 60, והכתיבות נשארות 5.
- [ ] בדיקה משווה את שמות השדות מול `recorded.py`.

### 2.4 כשמדידה חסרה

**מה רואים בסוף** — מערכת אחת נופלת, והמסך אומר מי לא נמדדה וממשיך להציג את השאר.

**בשרת**

- כל מחבר רץ בנפרד. ‏`TelemetryError` מוסיף את הרכיבים שלו ל־`missing`. איפוס של הריצה באמצע עוצר הכול עם שגיאה ברורה.
- שורה שה־`quality` שלה אינו `ok` נחשבת חסרה. מונה CRC שהתאפס מגיע עם `counter_reset`, ולא מחשבים ממנו הפרש.

**במסך**

- ערך `null` מוצג כ־״Not measured״ במסך ההשוואה, במקורות ובכיתובים של `speech.js`. גם הפרש CRC, כשהדגימה הקודמת חסרה או גדולה יותר.
- ליד כל מקור שחסר ב־`snapshot.missing` כתוב שהוא לא ענה.

**איך מנסים** — מפילים מחבר אחד בבדיקה, ובדפדפן משתמשים ב־`page.route` שמחזיר `null` ו־`missing`.

**DoD**

- [ ] בדיקה שמפילה כל מחבר בתורו ומוודאת ששאר הנתונים זהים.
- [ ] אין 0 על המסך שמקורו בנתון חסר, ואין שגיאות בקונסול.
