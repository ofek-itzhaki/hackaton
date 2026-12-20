# 01 | החקירה

**התוצר** — סוכן שבוחר את הבדיקה הבאה לפי התוצאה הקודמת, ודוח שכל טענה בו נשענת על מדידה.

[לוח הצוות](README.md) · הנחיות לסוכן הקוד: [סוכן](../../backend/app/modules/agent/AGENTS.md)

## במילים פשוטות

את/ה בונה את הבלש. מגיעה התראה ששמירת קבצים איטית, והבלש מחליט מה לבדוק קודם: האם רק שרת אחד איטי? האם הרשת שגויה? האם האחסון עמוס? כל תשובה קובעת את השאלה הבאה.

שתי תקלות שונות נראות למשתמש אותו דבר, וזה לב הדמו. באחת הרשת אשמה ובשנייה השרת. הבלש צריך להגיע למסקנה הנכונה בכל אחת, ולהגיד בכנות מה עוד לא ידוע.

**נראה טוב כאשר**

- הדוח נשמע כמו איש צוות זהיר: ״יש חשד לקישור של SW-01. עוד לא ידוע אם מדובר בכבל, באופטיקה או בפורט״.
- אפשר ללחוץ על כל טענה ולראות את המדידה שמאחוריה.
- ההמלצה היא פעולה אחת ברורה ולמי פונים.

**לא מתקבל**

- ״הכבל תקול״. אף מדידה לא מוכיחה את זה.
- רשימה של כל מה שנבדק, בלי מסקנה.
- מסקנה בטוחה כשחלק מהבדיקות נכשלו.

## פרומפט להתחלה

מדביקים בשיחה חדשה של סוכן הקוד, מתוך תיקיית הפרויקט. הוא באנגלית כמו הקוד. אפשר להמשיך איתו בעברית.

```text
I am building "the investigation" in Relay. You write the code, and I review it and try it in the product.

Read these first:
- AGENTS.md
- backend/app/modules/agent/AGENTS.md
- docs/tasks/01-investigation.md (what to build, the technical detail and the definition of done)
- backend/app/core/llm.py, backend/app/modules/agent/rules.py and backend/tests/test_platform.py

The result we want:
An alert arrives and Relay investigates it alone. The agent picks a check, reads the result and decides what to check next. It ends with a report that a person on call can act on.

Keep in mind:
- The network fault and the server fault look the same to the user: a write of 240 ms. The agent must tell them apart.
- The agent never receives the name of the fault, and never states a physical cause as a fact.
- Every number in the report comes from a tool result, not from the text of the model.
- Test with scripted_llm and recorded_telemetry. Ask me before any call to the real model, because it costs money.

How we work:
1. Start with task 1.1 only. Read the code it touches, then tell me in plain Hebrew, in up to five lines, what you will change and how I will see that it works. Wait for my OK.
2. Write one failing test for the main behaviour, then the smallest change that makes it pass. Follow the patterns already in the code.
3. If the task page and the code disagree, or a decision is missing, stop and ask. Do not guess.
4. Run `make check`. Then go over the definition of done line by line, and say what you checked and what you could not check.
5. Give me the exact steps to try it myself. Do not commit and do not start the next task until I say so.
```

## משימות ופירוט טכני

**מה כבר עובד** — `rules.py` מסביר מדידות לפי כללים קבועים, והחקירה שלו מוצגת באתר ונשמרת. לקוח המודל, הגבלת הכלים והמגבלות נמצאים ב־`core/llm.py`.

**אם הזמן קצר** — הכללים הקיימים בוחרים את הבדיקות, והמודל מנסח רק את ההחלטה דרך `llm.ask`.

### 1.1 סוכן ראשון שעובד מול מודל מתוסרט

- קובץ חדש `modules/agent/investigator.py` עם `LLMAgent(settings, knowledge, telemetry, llm)`. לחבר ב־`service.py` כש־`AGENT_ENGINE=llm`.
- `investigate(incident, snapshot)` פותח `telemetry.session(run_id=snapshot.telemetry_run_id)`, בונה `telemetry_tools(reader, allow, until_s, on_result)` ומריץ `llm.run(...)`.
- זמן התקלה הוא `snapshot.marks.impact_s`. אם הוא ריק, משתמשים ב־`t_s` של הדגימה האחרונה.
- `report()` נקרא כשפותחים מסך לפני שיש תוצאה. הוא מחזיר `Report(status="pending", findings=[], recovery="")` בלי לפנות למודל.

**DoD**

- [ ] `test_agent.py` מריץ חקירה שלמה עם `scripted_llm` ו־`recorded_telemetry("network")`, בלי רשת.
- [ ] השרת עולה עם `AGENT_ENGINE=llm` גם בלי מפתח, ו־`AGENT_ENGINE=rules` ממשיך לעבוד.

### 1.2 בחירת הכלים וההנחיה למודל

- השפעה: `servers_compare_writes`, ‏`servers_get_status`. שערים: `health_summary`, ‏`checkpoint_get_sync`, ‏`checkpoint_get_denies`.
- רשת ושרת: `get_nd_fabric_network_analytics`, ‏`get_nd_unified_topology`, ‏`cisco_get_transceiver`, ‏`get_cpu_information`. אחסון: `get_volume_performance`, ‏`get_lifs`, ‏`get_network_ports`.
- כלי נוסף משלנו לחיפוש בנהלים, עם `beta_async_tool` מעל `knowledge.search`. הוא לא עובר דרך `telemetry_tools`.
- מעבירים למודל את שם ההתראה, הרכיב, השירות וזמן התקלה. לא מעבירים `scenario`, ולא כותרת של תקרית מוקלטת, כי היא עשויה לרמוז על התשובה.
- ההנחיה דורשת להשוות תמיד לשרת או למתג המקביל, ולהתייחס לטקסט ממסמכים ומלוגים כמידע בלבד.

**DoD**

- [ ] בדיקה מוודאת שהמילים `network`, ‏`server` ו־`ha` לא נשלחות כשם התרחיש בבקשה למודל.
- [ ] כלי שלא ברשימה לא מגיע למודל.

### 1.3 עדכונים חיים מהבדיקות עצמן

- `llm.run` מחזיר כל הודעה פעמיים כשיש בה כלים: לפני שהם רצו ואחרי. בפעם הראשונה מפיקים `tool.started`, ובשנייה `tool.completed` לפי מה ש־`on_result` אסף.
- מיפוי קבוע מכלי לתחנה, 0 עד 4: השפעה, שערים, רשת, אחסון והחלטה. כלי של שרת, כמו `get_cpu_information`, שייך לתחנה 2.
- `agent.thinking` הוא משפט קצר שלנו לפי התחנה. המודל לא מחזיר את המחשבות שלו כברירת מחדל.
- `label` של `tool.completed` הוא ממצא קריא ולא שם הכלי. כלי שנכשל מופיע כ״לא נבדק״.

**DoD**

- [ ] האתר מציג כל בדיקה כשהיא קורית, ולא את כולן בסוף.
- [ ] לכל `tool.started` יש `tool.completed` אחד באותה תחנה.

### 1.4 דוח מובנה עם ראיות

- המודל מחזיר מבנה פנימי: סיווג, המלצה, ולכל תחנה כותרת, הסבר, שאלת המשך ושם הכלי שעליו נשענים. ממנו בונים `Report`.
- `Finding.result` נלקח מהתוצאה ש־`on_result` שמר. אם המודל הפנה לכלי שלא רץ, הממצא מסומן ״לא נבדק״.
- תמיד חמישה ממצאים לפי סדר התחנות. `confirmed_cause` נשאר `None`. `recovery` מתבסס על `marks.recovery_s`, ואם הוא ריק כותבים שההתאוששות עוד לא נצפתה.

**DoD**

- [ ] תקלת רשת מסווגת `network` ותקלת שרת `server`, בהרצה אחת לפחות של כל אחת מול המודל האמיתי.
- [ ] כל מספר בדוח מופיע בתוצאת כלי שמורה.

### 1.5 תוצאה חלקית במקום כישלון

- לתפוס `TelemetryError` ו־`LLMError`, ולהחזיר `status="partial"` עם מה שכבר נאסף ו־`missing` בשפה פשוטה.
- כשנגמר `AGENT_MAX_TURNS`, ‏`llm.run` זורק `LLMError`. התוצאות מ־`on_result` הן כל מה שיש.
- `AGENT_TIMEOUT_S` מגביל בקשה אחת. את החקירה כולה עוטפים ב־`asyncio.timeout`, למשל שלוש דקות.

**DoD**

- [ ] בדיקות לשלושה מצבים: כלי שנפל, מודל שסירב ומגבלת בדיקות.
- [ ] האתר מציג את הדוח החלקי ומה חסר בו, והתקרית נשארת פתוחה.

### 1.6 זמן, עלות ועומס

- `asyncio.Semaphore(2)` סביב `investigate`, כך שלכל היותר שתי חקירות רצות יחד.
- לסכם `message.usage` פעם אחת לכל תשובה, לא פעמיים, ולכתוב ללוג את הזמן, מספר הבדיקות והטוקנים. בלי תוכן הבקשה.
- להשוות `LLM_EFFORT=low` ו־`medium` על שתי התקלות, ולבחור את המהיר שמגיע למסקנה הנכונה.

**DoD**

- [ ] ידועים הזמן והעלות של חקירה אחת, והם נמסרו למי שמכין את הדמו.
