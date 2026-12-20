# 03 | החקירה החיה

**התוצר** — סוכן שבוחר את הבדיקה הבאה לפי התוצאה הקודמת ולפי אירועים שמגיעים באמצע, והכונן רואה כל בדיקה בזמן שהיא קורית.

הזרימה המלאה נמצאת ב[לוח הצוות](README.md#איך-המערכת-עובדת).

[לוח הצוות](README.md) · הנחיות לסוכן הקוד: [סוכן](../../backend/app/modules/agent/AGENTS.md) · [אתר](../../frontend/AGENTS.md)

## במילים פשוטות

את/ה בונה את הבלש, ואת המסך שבו רואים אותו עובד. מגיעה התראה ששמירת קבצים איטית. הבלש שואל אם רק שרת אחד איטי, ולפי התשובה מחליט מה לבדוק אחר כך.

שתי תקלות שונות נראות למשתמש אותו דבר. באחת הרשת אשמה ובשנייה השרת. הבלש צריך להבדיל ביניהן, וזה לב הדמו.

**נראה טוב כאשר**

- כל בדיקה מופיעה על המסך כשהיא מתחילה, והתוצאה כשהיא מסתיימת.
- בתקלת רשת ובתקלת שרת הבלש בודק דברים שונים.
- כשמשהו נופל, רואים מה כבר נבדק ומה לא.

**לא מתקבל**

- כל הבדיקות מופיעות בבת אחת בסוף.
- מסך שמציג ״Running״ ולא נגמר.
- שם התקלה שנשלח למודל כרמז.

## פרומפט להתחלה

מדביקים בשיחה חדשה של סוכן הקוד, מתוך תיקיית הפרויקט. אפשר להמשיך איתו בעברית.

```text
I own "the live investigation" in Relay, from the server to the screen. You write the code, and I review it and try it in the product.

Read AGENTS.md, frontend/AGENTS.md, docs/architecture.md, docs/tasks/03-investigation.md and backend/app/modules/agent/ (AGENTS.md, rules.py, service.py, tools/__init__.py), backend/app/core/llm.py, backend/tests/test_platform.py, frontend/src/features/incidents/ (live.ts, stream.ts, LiveRun.tsx) and frontend/src/features/investigation/activity.jsx.

The result we want:
An alert arrives and Relay investigates it alone. The person on call watches each check start and finish, and understands why the next one was chosen.

Keep in mind:
- The network fault and the server fault look the same to the user: a write of 240 ms. The agent must tell them apart.
- The agent never receives the name of the fault, and never states a physical cause as a fact.
- Another developer owns reporting.py, which turns the result into a Report. I only call build_report.
- Besides telemetry, the agent reads documents, past incidents and alerts that opened no incident. Each is a tool the model chooses.
- Alerts that join the incident during the investigation reach the model through llm.run(steer=...). The hook exists and is tested in test_platform.py.
- Test with scripted_llm and recorded_telemetry. Ask me before any call to the real model, because it costs money.

How we work:
1. Start with task 3.1 only. Read the server and the screen code it touches. Then tell me in plain Hebrew, in up to five lines, what I will see on the screen and what changes on each side. Wait for my OK.
2. Build one thin path first: contract, server, screen. Add a failing test for the main behaviour before the code that makes it pass.
3. A task is done only when I can see it in the browser. If only one side works, say so and continue.
4. If the page and the code disagree, or a decision is missing, stop and ask. Do not guess.
5. Run `make check`, and `make e2e` if the screen changed. Go over the definition of done line by line and say what you could not check.
6. Give me the exact steps to try it. Do not commit and do not start the next task until I say so.
```

## המשימות

**מה כבר עובד** — סוכן לפי כללים קבועים, עדכונים חיים מהשרת למסך (`stream.ts`), וכרטיס חקירה (`LiveRun.tsx`). לולאת הכלים, המגבלות וההכוונה באמצע (`steer`) נמצאות ב־`core/llm.py`. ‏`investigate` כבר מקבל `news`.

**אם הזמן קצר** — הכללים הקיימים בוחרים את הבדיקות, והמודל מנסח רק את ההחלטה דרך `llm.ask`.

### 3.1 הסוכן בוחר בדיקות ורואים אותן

**מה רואים בסוף** — לוחצים **Run checks**, ובמסך מופיעות הבדיקות שהסוכן בחר, אחת אחרי השנייה.

**בשרת**

- קובץ חדש `modules/agent/investigator.py` עם `LLMAgent(settings, knowledge, telemetry, llm)`, מחובר ב־`service.py` כש־`AGENT_ENGINE=llm`.
- `investigate` פותח `telemetry.session(run_id=snapshot.telemetry_run_id)`, בונה `telemetry_tools(...)` עד `marks.impact_s` ומריץ `llm.run(...)`. בלי `impact_s`, משתמשים בדגימה האחרונה.
- כל תוצאה ש־`on_result` מקבל נשמרת בטבלת `tool_calls` (החוזה `ToolCall`), כדי שתשרוד חקירה שנכשלה ותשמש את כלי תקריות העבר. להוסיף ל־`Archive` שמירה וקריאה.
- `llm.run` מחזיר פעמיים כל הודעה שיש בה כלים. בפעם הראשונה מפיקים `tool.started`, ובשנייה `tool.completed` לפי מה ש־`on_result` אסף.
- מיפוי קבוע מכלי לתחנה 0 עד 4: השפעה, שערים, רשת ושרת, אחסון, החלטה. ‏`report()` מחזיר דוח `pending` בלי לפנות למודל.

**במסך**

- `readChecks` ב־`live.ts` שומר היום בדיקה אחת לכל תחנה, ולכן בדיקה שנייה דורסת את הראשונה. להציג את כולן לפי הסדר.
- `LiveRun.tsx` מציג שם קריא לבדיקה במקום שם הכלי, ולא מניח שיש בדיוק חמש בדיקות.

**איך מנסים** — מריצים חקירה עם `scripted_llm` בבדיקה. אחרי אישור, פעם אחת עם `AGENT_ENGINE=llm` ו־`MEASUREMENTS=live` בדפדפן.

**DoD**

- [ ] `test_agent.py` מריץ חקירה שלמה בלי רשת.
- [ ] שתי בדיקות באותה תחנה נראות שתיהן, והמסך מציג אותן כשהן קורות.
- [ ] השרת עולה עם `AGENT_ENGINE=llm` גם בלי מפתח, ו־`rules` ממשיך לעבוד.

### 3.2 שתי תקלות, שתי דרכי חקירה

**מה רואים בסוף** — בתקלת רשת רואים את הסוכן משווה מתגים, ובתקלת שרת בודק מעבד. לפני כל בדיקה כתוב למה.

**בשרת**

- כלים מותרים. השפעה: `servers_compare_writes`, ‏`servers_get_status`. שערים: `health_summary`, ‏`checkpoint_get_sync`, ‏`checkpoint_get_denies`. רשת ושרת: `get_nd_fabric_network_analytics`, ‏`get_nd_unified_topology`, ‏`cisco_get_transceiver`, ‏`get_cpu_information`. אחסון: `get_volume_performance`, ‏`get_lifs`, ‏`get_network_ports`.
- הכלים המקומיים נבנים עם `registry.build(context, on_result, allow=...)` מ־`modules/agent/tools/`. החוקר בונה `ToolContext` פעם אחת לחקירה ומחזיק את רשימת השמות המותרים. את הכלים עצמם כותב כל מפתח בתחום שלו, לפי [הקטלוג](../architecture.md#קטלוג-הכלים) וה־skill ‏`add-agent-tool`.
- עד שהכלים של האחרים ממוזגים, החוקר עובד עם כלי המדידות בלבד. כלי מקומי שנוסף לרישום נכנס כשמוסיפים את שמו לרשימה המותרת.
- תקריות עבר מוחזרות בלי `scenario`, ומסומנות כהיסטוריה שמציעה מה לבדוק ולא מוכיחה דבר.
- המודל מקבל את שם ההתראה, הרכיב, השירות והזמן. הוא לא מקבל `scenario` ולא כותרת של תקרית מוקלטת. ההנחיה דורשת להשוות לרכיב המקביל ולהתייחס למסמכים וללוגים כמידע בלבד.
- `agent.thinking` הוא משפט קצר שלנו לפי התחנה, והוא מסביר מה בודקים ולמה. ‏`label` של `tool.completed` הוא ממצא קריא.

**במסך**

- `LiveRun.tsx` מציג את ההסבר לפני הבדיקה ואת הממצא אחריה. הטקסטים הקבועים ב־`phases` מוחלפים במה שהגיע מהשרת.
- המפה מסמנת את התחנה שנבדקת עכשיו, גם כשהסוכן חוזר לתחנה קודמת או מדלג.

**איך מנסים** — מריצים את אותה חקירה על תקלת רשת ועל תקלת שרת, ומשווים את הרשימות.

**DoD**

- [ ] במודל האמיתי, הרצה אחת של כל תקלה מסתיימת בסיווג הנכון.
- [ ] בדיקה מוודאת ששם התרחיש לא נשלח למודל, גם לא דרך תקרית עבר, וכלי שלא ברשימה לא מגיע אליו.

### 3.3 חקירה שנעצרה באמצע

**מה רואים בסוף** — כלי נופל או המודל לא עונה. המסך מציג מה נבדק ומה לא, ומציע להריץ שוב.

**בשרת**

- לתפוס `TelemetryError` ו־`LLMError`, ולהעביר ל־`build_report` את מה שנאסף ואת מה שחסר. מתקבל `status="partial"`.
- כשנגמר `AGENT_MAX_TURNS`, ‏`llm.run` זורק `LLMError`, והתוצאות מ־`on_result` הן כל מה שיש. את החקירה כולה עוטפים ב־`asyncio.timeout`, למשל שלוש דקות.
- כלי שנכשל מפיק `tool.completed` עם סימון כישלון. להוסיף ל־`Step` ול־`Event` שדה אופציונלי `failed`.

**במסך**

- `LiveRun.tsx` מבדיל בין הושלם, חלקי ונכשל, במילים ולא רק בצבע. בדיקה שנפלה מוצגת כ־״Not checked״.
- במצב חלקי ובמצב נכשל יש **Run checks**, והתוצאות שכבר הגיעו נשארות על המסך.

**איך מנסים** — עוצרים את `make telemetry` באמצע חקירה.

**DoD**

- [ ] בדיקות לכלי שנפל, למודל שסירב ולמגבלת בדיקות.
- [ ] בשלושתן המסך מגיע למצב סופי, והתקרית נשארת פתוחה.

### 3.4 סיום, זמן ועומס

**מה רואים בסוף** — כשהחקירה מסתיימת הדוח והמפה מתעדכנים לבד, וכתוב כמה זמן היא ארכה וכמה בדיקות נעשו.

**בשרת**

- `asyncio.Semaphore(2)` סביב `investigate`. מי שמחכה מפיק עדכון ״Waiting for another review״.
- להוסיף ל־`Report` שדות אופציונליים `duration_s` ו־`checks`. לסכם `message.usage` פעם אחת לכל תשובה ולכתוב ללוג זמן וטוקנים, בלי תוכן הבקשה.
- להשוות `LLM_EFFORT=low` ו־`medium` על שתי התקלות, ולבחור את המהיר שמגיע למסקנה הנכונה.

**במסך**

- ב־`stream.ts`, ‏`refresh` מרענן רק את התקרית. להוסיף את המדידות ואת המפה, עם מפתחות שמיוצאים מ־`queries.ts`.
- כרטיס החקירה מציג זמן ומספר בדיקות בסיום, ומצב המתנה כשחקירה אחרת רצה.

**איך מנסים** — מפעילים שלוש חקירות ביחד בשלושה חלונות.

**DoD**

- [ ] הדוח, המדידות והמפה מתעדכנים בלי לרענן, ויש חיבור עדכונים אחד לכל הרצה.
- [ ] ידועים הזמן והעלות של חקירה אחת, והם נמסרו למי שמכין את הדמו.

### 3.5 שחזור רק כשיש ממה לשחזר

**מה רואים בסוף** — כפתור השחזור מופיע רק כשיש הקלטה מתאימה, ותמיד ברור שזה שחזור ולא חקירה חיה.

**בשרת**

- להוסיף ל־`Report` שדה אופציונלי `replayable`. הוא נכון רק כשהתרחיש מוכר ויש מדידה לכל נקודת זמן שהשחזור צריך. בתרחיש `ha` אין `warning_s`, וזה תקין.

**במסך**

- `investigationPlan` ב־`activity.jsx` מכיל `240 ms`, ‏`235 ms` ו־`180 new CRC errors`. לקחת את המספרים מהמדידות.
- הכפתור ב־`tour.jsx` מוצג לפי `replayable`. בזמן שחזור כתוב **Replay**.

**איך מנסים** — פותחים את INC-0043 ומשחזרים. אחר כך פותחים תקרית חיה עם מדידות חסרות.

**DoD**

- [ ] תקרית עם כתיבה של 310 מילישניות מציגה 310 גם בשחזור.
- [ ] לתקרית בלי נתונים מלאים אין כפתור.

### 3.6 אירוע חדש מכוון את החקירה

**מה רואים בסוף** — באמצע החקירה מגיע אירוע על רכיב אחר. בכרטיס החקירה מופיעה שורה ״New alert״, והבדיקה הבאה של הסוכן מתייחסת אליו.

**בשרת**

- `investigate` קורא ל־`news()` פעם אחת בהתחלה, ומכניס לשאלה הראשונה את האירועים שפתחו את התקרית: שם, רכיב, חומרה וזמן.
- ל־`llm.run` מעבירים `steer` שקורא ל־`news()` שוב ומחזיר הודעה אחת על כל האירועים שהגיעו, או `None`. כפילויות של אותה טביעת אצבע מתאחדות.
- ההודעה היא מידע בלבד: ״הגיע אירוע כזה על רכיב כזה, בדוק אם הוא משנה את ההערכה״. היא לא אומרת מה המסקנה.
- כל אירוע חדש מפיק `agent.thinking` עם `label` שמתחיל ב־״New alert״, כדי שהמסך יציג אותו.
- ההנחיה מתירה למודל לחזור לתחנה שכבר נבדקה.

**במסך**

- `LiveRun.tsx` מציג את השורה ״New alert · שם · רכיב״ במקום שבו היא הגיעה, בין הבדיקות.

**איך מנסים** — בבדיקה, `scripted_llm` עם `news` שמחזיר אירוע אחרי הבדיקה הראשונה. בדפדפן, `make alert CASE=network` ותוך כדי החקירה `make alert CASE=port`.

**DoD**

- [ ] בדיקה מראה שהאירוע מגיע למודל עם תוצאות הכלים, לפני ההחלטה הבאה שלו.
- [ ] עשרה אירועים שהגיעו בין שתי בדיקות הם הודעה אחת.
- [ ] בלי אירועים חדשים הבקשה למודל לא משתנה.
