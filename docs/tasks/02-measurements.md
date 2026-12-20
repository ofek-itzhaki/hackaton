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

Read AGENTS.md, frontend/AGENTS.md, docs/tasks/02-measurements.md and backend/app/modules/integrations/ (AGENTS.md, live.py, servers.py, cisco.py, recorded.py), backend/app/contracts/integrations.py, backend/app/core/telemetry.py, frontend/src/features/investigation/measured.ts, investigation.jsx and frontend/src/features/integrations/SourcePanel.tsx.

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

**מה כבר עובד** — מדידות חיות של שרתים ומתגים, מסך השוואה (**Compare samples**) ומסך מקורות (**Sources & servers**). שערים ואחסון עוד לא מחוברים ומוצגים כ״Not measured״.

**אם הזמן קצר** — עושים קודם את 2.3, כי שערים ואחסון חסרים בכל תקלה חיה.

### 2.1 מדידות חיות של שרתים ומתגים

**מה כבר מוכן** — `live.py`, ‏`servers.py` ו־`cisco.py` קוראים מהמעבדה, והמספרים מופיעים על המפה, בחקירה וב־**Compare samples**. בראש המסך כתוב ״Live data״ או ״Recorded data״. נשאר מסך המקורות.

**מה רואים בסוף** — **Sources & servers** מציג מה נמדד בכל רכיב בשורות קריאות, ולא כ־JSON.

**בשרת**

- מקור שעוד לא מחובר לא מופיע היום ב־`LiveIntegrations.list()`. להחזיר גם אותו, עם שדה אופציונלי ב־`Source` שאומר שהוא לא מחובר.

**במסך**

- `SourcePanel.tsx` מציג לכל שרת כתיבה, מעבד והמתנה, ולכל מתג מצב פורט ושגיאות CRC. ערך חסר הוא ״Not measured״. ה־JSON נשאר מאחורי פתיחה.

**איך מנסים** — עם `MEASUREMENTS=live` ב־`.env`: ‏`make telemetry`, ‏`start network`, ואז `make dev`. אחרי דקה פותחים את INC-0043, לוחצים **Start** ופותחים את המסך.

**DoD**

- [ ] ראיתי בעצמי 240 ו־5 מילישניות ו־180 שגיאות חדשות ממדידה חיה, ובתקלת שרת 235 המתנה מקומית.
- [ ] מסך המקורות מציג את אותם מספרים בלי JSON.

### 2.2 הרגע של ההתראה הזאת

**מה כבר מוכן** — `find_marks` ב־`live.py` מוצא לפני, אזהרה, תקלה והתאוששות במדידות, ובורר הזמן מציג רק את מה שנמצא. אבל הוא מחפש רק ב־16 הדגימות האחרונות, 7.5 דקות של זמן מעבדה, ולא יודע על איזו התראה מדובר.

**מה רואים בסוף** — התראה שהגיעה באיחור, או חקירה שהתחילה מאוחר, עדיין מציגות את התקלה הנכונה.

**בשרת**

- `observed_at` הוא שעון אמיתי ו־`t_s` הוא זמן המעבדה. מתרגמים את `incident.opened_at` לזמן מעבדה, ומסיימים את החלון קצת אחריו במקום בהווה.
- אם היו שתי תקלות, בוחרים את זו שלפני ההתראה. היום נבחרת הכתיבה האיטית ביותר.
- אם ההיסטוריה כבר נמחקה, מחזירים `Unavailable` עם הסבר ברור.

**במסך**

- ב־**Compare samples**, ליד כל רגע מופיעה גם השעה האמיתית ולא רק `+120 s`.

**איך מנסים** — מפעילים תקלה, מחכים חמש דקות, מריצים `make alert` ופותחים **Compare samples**.

**DoD**

- [ ] חקירה שהתחילה חמש דקות אחרי התקלה עדיין מציגה את שנייה 120.
- [ ] בדיקה עם שתי תקלות באותה ריצה בוחרת את הנכונה.

### 2.3 אחסון ושערים

**מה רואים בסוף** — רואים שהאחסון תקין בזמן שהכתיבה איטית, ושער הגיבוי למטה בתקלת יתירות.

**בשרת**

- מחבר חדש נוסף לרשימה `CONNECTORS` ב־`live.py`, וזה כל החיבור. אפשר להעתיק את המבנה של `servers.py`.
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

- מחבר שנופל כבר מוסיף את הרכיבים שלו ל־`missing` והשאר ממשיכים. נשאר לוודא שכשלון של מתג אחד לא מוחק את מה שנמדד במתג השני.
- איפוס של המעבדה באמצע עוצר את החקירה, אבל על המסך כתוב רק ״A provider failed״. להעביר את ההודעה של `Unavailable`.
- שורה שה־`quality` שלה אינו `ok` נחשבת חסרה. מונה CRC שהתאפס מגיע עם `counter_reset`, ולא מחשבים ממנו הפרש.

**במסך**

- ערך `null` כבר מוצג כ־״Not measured״ במפה, בהשוואה ובכיתובים. להשלים את מסך המקורות.
- ליד כל מקור שחסר ב־`snapshot.missing` כתוב שהוא לא ענה.

**איך מנסים** — מפילים מחבר אחד בבדיקה, ובדפדפן משתמשים ב־`page.route` שמחזיר `null` ו־`missing`.

**DoD**

- [ ] בדיקה שמפילה כל מחבר בתורו ומוודאת ששאר הנתונים זהים.
- [ ] אין 0 על המסך שמקורו בנתון חסר, ואין שגיאות בקונסול.
