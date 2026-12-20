# 04 | מדידות ומפה

**התוצר** — תמונת מצב אחת של התקרית מארבעה מקורות, ומפה שנבנית ממנה.

[לוח הצוות](README.md) · הנחיות לסוכן הקוד: [מדידות](../../backend/app/modules/integrations/AGENTS.md) · [מפה](../../backend/app/modules/topology/AGENTS.md)

## במילים פשוטות

את/ה העיניים של המוצר. ארבע מערכות שונות מודדות את אותה תקלה, וכל אחת מדברת בשפה משלה. התפקיד שלך הוא לאסוף מהן תמונה אחת של הרגע שבו זה קרה.

זה עניין של תזמון. התקלה נראית לכמה שניות ונעלמת, וההתראה מגיעה קצת אחריה. מי שבודק ״מה המצב עכשיו״ יראה שהכול תקין ויפספס אותה.

**נראה טוב כאשר**

- רואים זה ליד זה שרת איטי ושרת תקין, מאותו רגע בדיוק.
- אם מערכת אחת לא ענתה, כתוב מי חסרה והשאר מוצגות.
- המפה מציגה רק חיבורים שמישהו דיווח עליהם.

**לא מתקבל**

- מדידה מרגע אחד שמוצגת ליד מדידה מרגע אחר.
- 0 במקום ״לא נמדד״.
- קו במפה שמבוסס על ניחוש.

## פרומפט להתחלה

מדביקים בשיחה חדשה של סוכן הקוד, מתוך תיקיית הפרויקט. הוא באנגלית כמו הקוד. אפשר להמשיך איתו בעברית.

```text
I am building "live measurements and the map" in Relay. You write the code, and I review it and try it in the product.

Read these first:
- AGENTS.md
- backend/app/modules/integrations/AGENTS.md and backend/app/modules/topology/AGENTS.md
- docs/tasks/04-measurements.md (what to build, the technical detail and the definition of done)
- backend/app/contracts/integrations.py, backend/app/core/telemetry.py and backend/app/modules/integrations/recorded.py

The result we want:
Relay collects what the servers, switches, gateways and storage measured at the moment of the fault, and keeps it as one consistent picture. Every conclusion and every screen is built on it.

Keep in mind:
- A slow write is visible in a single sample. Read with at_s, because "now" looks healthy again.
- Missing data is None plus an entry in "missing". It is never zero and never the last known value.
- Connectors translate field names. They do not decide what is wrong.
- The shape of the live snapshot must match recorded.py, because the map and the rules agent read it.

How we work:
1. Start with task 4.1 only. Read the code it touches, then tell me in plain Hebrew, in up to five lines, what you will change and how I will see that it works. Wait for my OK.
2. Write one failing test for the main behaviour, then the smallest change that makes it pass. Follow the patterns already in the code.
3. If the task page and the code disagree, or a decision is missing, stop and ask. Do not guess.
4. Run `make check`. Then go over the definition of done line by line, and say what you checked and what you could not check.
5. Give me the exact steps to try it myself. Do not commit and do not start the next task until I say so.
```

## משימות ופירוט טכני

**מה כבר עובד** — `recorded.py` מחזיר מדידות מוקלטות, והמפה נבנית מהן. הלקוח למדידות החיות נמצא ב־`core/telemetry.py`. המבנה של מחבר, `Connector` ו־`Reading`, מוגדר ב־`contracts/integrations.py`.

**אם הזמן קצר** — מחברים חיים לשרתים ולמתגים בלבד. שאר הרכיבים מוצגים כ״לא נמדד״.

### 4.1 מחברים לשרתים ולמתגים

- `servers.py` קורא `servers_compare_writes`. ‏`write_ms` של SRV-01 הופך ל־`probe_a_ms` ושל SRV-02 ל־`probe_b_ms`. ‏`cpu_pct` ו־`local_wait_ms` נלקחים מ־SRV-01. כל `data` נשמר ב־`hosts[id]`.
- `cisco.py` קורא `get_nd_fabric_network_analytics` לכל מתג. ‏`crc_total` הופך ל־`sw01_crc` או `sw02_crc`. את התוצאה המלאה שומרים ב־`calls` במבנה `tool`, ‏`arguments`, ‏`result`, כי המפה קוראת משם.
- `get_nd_unified_topology` ממלא את `lldp`. לפני שנייה 90 הוא ריק והכלי מדווח על המתגים כחסרים. רק החיבור לא ידוע: מתג שהפורט שלו נמדד לא נכנס ל־`missing`.
- שורה שה־`quality` שלה אינו `ok` נחשבת חסרה.

**DoD**

- [ ] `test_servers.py` ו־`test_cisco.py` מול `recorded_telemetry`: בשנייה 120 מתקבלים 240 ו־5, ו־`crc_delta` של 180.
- [ ] בתקלת השרת אותה כתיבה איטית מופיעה עם המתנה מקומית של 235 ו־0 שגיאות.

### 4.2 תמונת מצב חיה

- `live.py` עם `LiveIntegrations(telemetry)`, מחובר ב־`service.py` ל־`MEASUREMENTS=live`. ‏`list()` מחזיר את המקורות עם `mode="live"`.
- `snapshot(incident)` פותח session אחד, קורא את כל המחברים לכל נקודת זמן ברשת של 30 שניות, וממזג ל־`Sample` ול־`Snapshot`.
- `hosts`, ‏`gateway`, ‏`interfaces` ו־`calls` נלקחים מרגע התקלה. ‏`telemetry_run_id` נלקח מ־`reader.run_id`.
- עד 4.4 משתמשים בשנייה 120 קבועה, וממזגים ל־`main` כדי לשחרר את שאר הצוות.

**DoD**

- [ ] עם `make telemetry` ו־`MEASUREMENTS=live`, המסך מציג את תקלת הרשת ממדידות חיות.
- [ ] איפוס של המקור באמצע הקריאה מסתיים בשגיאה ברורה ולא בערבוב של שתי ריצות.

### 4.3 מחברים לאחסון ולשערים

- `netapp.py` קורא `get_volume_performance`. ‏`volume_ms` הוא `write_latency_ms` מהשורה שה־`kind` שלה הוא `volume`, לא `performance`. ‏`get_lifs` ממלא את `interfaces`.
- `checkpoint.py` קורא `health_summary`. ‏`gateway` נראה כך: `{"CP-01": "active", "CP-02": "standby", "sync": "in_sync"}`, לפי `members[].state`. את אותם ערכים מוסיפים גם לדגימה.
- סנכרון `unavailable` הוא מדידה אמיתית, ולא נתון חסר.

**DoD**

- [ ] בתקלת היתירות CP-02 מוצג `down` בשנייה 60 והכתיבות נשארות 5.
- [ ] המבנה של התוצאה זהה ל־`recorded.py`, לפי בדיקה שמשווה את שמות השדות.

### 4.4 מציאת רגע התקלה

- `observed_at` הוא שעון אמיתי ו־`t_s` הוא זמן המעבדה. הולכים אחורה בקפיצות של 30 שניות, ומתחילים מהדגימה האחרונה לפני `incident.opened_at`.
- חריגה: כתיבה של 200 מילישניות ומעלה, פורט `down`, או שער שאינו `active` או `standby`. ‏`rising_3` הוא אזהרה בלבד.
- `impact_s` היא הדגימה החריגה הראשונה ברצף. ‏`warning_s` היא האזהרה שלפניה, אם הייתה. ‏`baseline_s` תקינה לפני שתיהן.
- `recovery_s` היא הדגימה התקינה השלישית ברצף אחרי התקלה. אם עוד לא הגיעה, היא ריקה.
- המקור שומר כ־21 דקות. אם התקלה כבר נמחקה, מחזירים שגיאה ברורה ולא את המצב הנוכחי.

**DoD**

- [ ] התראה שנשלחת דקה אחרי התקלה עדיין מוצאת את שנייה 120 בתקלת הרשת.
- [ ] ארבעת התרחישים מקבלים `impact_s` נכון: 120, 120, 30 ו־30.

### 4.5 נתון חסר ומחבר שנפל

- כל מחבר רץ בתוך `try` נפרד. ‏`TelemetryError` מוסיף את הרכיבים שלו ל־`missing` והשאר ממשיכים. איפוס של הריצה עוצר הכול.
- מונה CRC שהתאפס מגיע עם `counter_reset`. לא מחשבים ממנו הפרש שלילי.
- רכיב נכנס ל־`missing` פעם אחת, עם המזהה שמופיע במפה.

**DoD**

- [ ] בדיקה שמפילה כל מחבר בתורו ומוודאת ששאר הנתונים זהים.
- [ ] אין במוצר ערך 0 שמקורו בנתון חסר.

### 4.6 מפה מתמונה חלקית

- `topology/service.py` קורא היום ישירות `hosts[key]`, ‏`facts[key]` ו־`interfaces[n-1]` ונופל כשמשהו חסר. לעבור לקריאה בטוחה.
- רכיב חסר מקבל `status="unknown"`. לתאם עם מפתח 3 את השם הזה.
- קישור עם `origin="lldp"` מופיע רק אם דווח. ממשק אחסון מותאם לפי `current_node` ולא לפי מיקום ברשימה.

**DoD**

- [ ] `test_topology.py` עם תמונה ריקה, תמונה חלקית ותמונה מלאה.
- [ ] שמונת הרכיבים מופיעים תמיד, גם כשאין עליהם מידע.
