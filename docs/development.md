# מדריך פיתוח | Relay

## מבנה הפרויקט

```text
backend/app/
  main.py                  FastAPI + lifespan
  contracts/               Pydantic models and Protocols
  core/                    settings, wiring, telemetry, model, storage, errors
  modules/<domain>/        router.py, service.py, optional models.py
  modules/incidents/investigation.py   one investigation, from alert to stored report
  modules/agent/tools/     registry of the read tools the model may call
  data/                    the lab: devices, design and service map
  demo/                    everything that exists only with DEMO=true
backend/migrations/        Alembic
frontend/src/
  app/                     layout, providers, entry point, styles
  lib/                     HTTP client and QueryClient factory
  generated/api.ts         generated from docs/openapi.json
  components/ui/           existing UI components and license
  features/<domain>/       api.ts, queries.ts, mutations.ts, views
  features/investigation/  workspace, map, playback and side chat
frontend/e2e/              browser tests
docs/tasks/                personal checklists and integration times
docs/architecture.md       how the model investigates, and the catalog of its tools
.claude/skills/            instructions that a coding agent loads for one kind of task
```

שרת אחד מחבר חמישה תחומים. כיוון התלויות אחד: `contracts` ← `core` ← `modules` ← `demo` ← `main`, ו־`tests/test_architecture.py` נכשל כשמפרים אותו. הקריאות בין המודולים הן קריאות Python דרך ממשקים. פרטי HTTP מרוכזים בנתבים. שירות חיצוני יכול להיכנס דרך מחבר בתחום שלו.

## איך המערכת עובדת

```text
Grafana ─אירועים─▶ שיוך ─תקרית─▶ חקירה ─▶ דוח אחד
                     │              ▲   ▲
                     └─ אירוע חדש ──┘   └─ מדידות · ידע · תקריות עבר · אירועים אחרים
```

1. **כל אירוע נשמר**, בכל חומרה, גם אם לא שויך לשום דבר.
2. **שיוך.** אירוע בחומרה `critical` מחפש תקרית שהוא שייך אליה. רכיב השיוך מחזיר תקרית ומידת ביטחון בין 0 ל־1.
   - עד 10 דקות מהאירוע האחרון של התקרית מספיק ביטחון של 70%. עד שעה נדרש 90%. אחרי שעה האירוע לא מצטרף. בתקרית סגורה סופרים מרגע הסגירה.
   - אם אין תקרית מתאימה, האירוע פותח תקרית חדשה והחקירה שלה מתחילה לבד.
   - אירוע בחומרה נמוכה לא פותח תקרית. הוא מצטרף אם הוא מתאים, ואחרת מחכה שהסוכן יקרא אותו.
3. **חקירה.** הסוכן בוחר בלולאה כלי קריאה: מדידות, מסמכי הידע, תקריות עבר עם האירועים שלהן, ואירועים שלא פתחו תקרית.
4. **הכוונה באמצע.** אירוע שמצטרף בזמן חקירה מגיע לסוכן בין שתי בדיקות, כהודעה אחת על כל מה שהגיע. אחרי שהחקירה הסתיימה, חקירה נוספת מתחילה רק אם האירוע מזכיר רכיב שעוד לא נבדק.
5. **דוח.** לתקרית יש דוח עדכני אחד, לא משנה כמה אירועים וחקירות היו בה.

בקוד, ״אירוע״ של Grafana נקרא `Alert`. ‏`Event` בקוד הוא צעד אחד בחקירה.

מה מכל זה כבר כתוב ומה עוד לא מפורט בטבלה ב־[AGENTS.md](../AGENTS.md#how-an-alert-becomes-a-report).

## לוגים

אין עדיין מקור לוגים אמיתי. `modules/integrations/logs.py` גוזר שורות לוג מהמדידות שב־`Snapshot`: כל שורה היא שינוי שנמדד בין שתי דגימות. `AgentProvider.ask_infrastructure` מקבל את השורות ועונה על שאלה שאינה קשורה לתקרית. ב־`RulesAgent` הסינון הוא לפי שם רכיב, אתר ומילות מפתח בעברית ובאנגלית. מי שמממש סוכן אמיתי צריך לממש גם את הפעולה הזו.

## הוספת פיצ׳ר מתחילתו ועד סופו

1. מגדירים את הקלט והפלט ב־`contracts/` ומריצים `make types`.
2. מרחיבים את `modules/<domain>/service.py`. הקוד שם כבר עובד, ולכן משפרים אותו במקום. פונקציית `build` בסוף הקובץ מקבלת את ההגדרות והשירותים המשותפים.
3. מוסיפים נתיב ב־`router.py` ובדיקה ב־`backend/tests/`.
4. מוסיפים שאילתה ותצוגה ב־`frontend/src/features/<domain>/`.
5. בודקים בדפדפן ומריצים `make check`.

| רוצים | משתמשים ב־ |
|---|---|
| לקרוא מדידה | `async with telemetry.session() as reader` ואז `reader.call(name, at_s=...)` |
| לתת למודל לבחור בדיקות | `telemetry_tools(...)` יחד עם `llm.run(...)` |
| לשאול את המודל שאלה אחת | `llm.ask(system, prompt, Output)` |
| לתת למודל יכולת חדשה | כלי ב־`modules/agent/tools/` עם `@tool`, לפי ה־skill ‏`add-agent-tool` |
| להעביר למודל אירוע שהגיע באמצע חקירה | `llm.run(..., steer=fn)`. הטקסט ש־`fn` מחזיר מצטרף לתוצאות הכלים |
| לדעת אילו אירועים הצטרפו לתקרית | `news()` שמגיע ל־`AgentProvider.investigate`, מעל `AlertLog.take` |
| להחליט אם אירוע שייך לתקרית | `AlertMatcher.match(alert, candidates)` והספים `MATCH_*` מ־`core/config.py` |
| לשמור או לקרוא תוצאה | `core/archive.py` |
| להחזיר שגיאה צפויה | `NotFound`, ‏`InvalidInput` או `Unavailable` מ־`core/errors.py` |
| לבדוק בלי רשת | `recorded_telemetry` ו־`scripted_llm` מ־`tests/fakes.py` |

דוגמה עובדת לכל אלה נמצאת ב־`backend/tests/test_platform.py`.

לקוח המודל מאפשר ל־Anthropic להעביר למודל חלופי בקשה שהמודל הראשון סירב לה. כדי לבטל, הסירו את `fallbacks` ואת `betas` מ־`core/llm.py`.

### הגדרות

מעתיקים את `.env.example` ל־`.env` ומשנים רק מה שצריך. משתני סביבה מקבלים עדיפות, והקובץ לא עולה ל־Git. `API_PORT`, ‏`WEB_PORT`, ‏`API_HOST` ו־`TELEMETRY_DIR` מוגדרים בטרמינל. `make doctor` מציג מה זמין, ו־`GET /api/readiness` מחזיר את אותו מידע לשרת פעיל.

`DEMO=true` מפעיל את ההדגמה שעובדת בלי רשת: שלוש תקריות לדוגמה, נוהל והיסטוריה לדוגמה, `MEASUREMENTS=recorded`, ‏`AGENT_ENGINE=rules`, והתראות שבוחרות תקרית בתווית `incident_id`. בלי ההגדרה ברירת המחדל היא `live` ו־`llm`, השרת מסרב לעלות עם `recorded` או `rules`, והתווית `incident_id` לא משפיעה על השיוך. הבדיקות ב־`backend/tests` רצות במצב חי. בדיקה שצריכה את תקריות הדוגמה או את המדידות המוקלטות מסומנת ב־`@pytest.mark.demo`, ובדיקות של קוד ההדגמה עצמו נמצאות ב־`backend/tests/demo`. אף בדיקה לא יכולה להתחבר לרשת.

## הממשק בין האתר לשרת

האתר פונה לנתיבים יחסיים תחת `/api`. Next מעביר אותם ל־FastAPI. כל רשומת מטמון של תקרית מזוהה לפי מזהה התקרית, וכל יומן לפי מזהה ההרצה.

| שימוש | נתיבים עיקריים |
|---|---|
| רשימת התקריות | `GET /api/incidents`, נקרא מחדש כל 2 שניות. כולל את ההרצה האחרונה של כל תקרית |
| פתיחת תקרית | במקביל `GET /api/incidents/{id}/report`, `/api/incidents/{id}/snapshot` ו־`/api/topology?incident_id=…` |
| תצפיות | `GET /api/integrations` ו־`GET /api/devices/{device_id}?incident_id=…` |
| צ׳אט | `POST /api/chat` עם `incident_id`, `question`, `context` ו־`at_s` אופציונלי |
| הבדיקה הבאה | `POST /api/incidents/{incident_id}/next-check`. התשובה היא `Answer`. קריאות האופטיקה מדומות בהדגמה בלבד ונמצאות ב־`demo/optics.py` |
| צ׳אט על התשתית | `POST /api/chat/infrastructure` עם `question`. ‏`GET /api/logs` מחזיר את שורות הלוג של כל האתרים |
| מסמכים | `GET/POST /api/knowledge/documents`, מחיקה ב־`DELETE /api/knowledge/documents/{id}`, חיפוש ב־`POST /api/knowledge/search` |
| הפעלה | `POST /api/webhooks/grafana` או `POST /api/investigations` |
| מעקב | `GET /api/investigations/{run_id}/events` ואז `GET /api/investigations/{run_id}/stream?after=…` |

`telemetry_run_id` מזהה את ריצת המדידות. `Run.id` הוא המזהה הייחודי של חקירה ביישום. האירועים מקבלים `seq` עולה. בחיבור מחדש נלקח הגבוה מבין `after` ו־`Last-Event-ID`. בדמו יש התחלה, חמש בדיקות עם מחשבה (`agent.thinking`), התחלה וסיום, ולבסוף סיום או כשל. הסוכן מפיק את העדכונים ב־`AgentProvider.investigate`, ומודול התקריות ממספר ושומר אותם. ‏`Incident.status` הוא `open` או `resolved`; ‏״בחקירה״ נגזר מ־`latest_run.status`. עם `DEMO=true` התראת firing עם `incident_id` פותחת את התקרית ו־resolved סוגרת אותה. אחרי משימות 1.1 ו־1.2 השיוך נעשה לפי ביטחון וזמן, כמתואר למעלה. הרצות ברקע תלויות בתהליך המקומי. עצירתו באמצע חקירה אינה מחדשת את העבודה. בהפעלה הבאה ההרצה מסומנת ככשל.

בממשק שהועבר מהדמו יש שש עמדות ציוד במיקומים קבועים. לכל תרחיש נדרשים חמישה ממצאים לפי הסדר השפעה, שערים, מתגים, אחסון והחלטה. השחזור קורא כרגע דגימות לפי מיקומן. [משימה 2.2](tasks/02-measurements.md) מעבירה אותו לנקודות הזמן ב־`snapshot.marks`. ההקלטות נמצאות ב־`backend/app/data`.

## הוספת שאילתה לפרונט

1. הגדירו פונקציה מוקלדת ב־`features/<domain>/api.ts` באמצעות `api.GET` ו־`unwrap`. העבירו `signal` כדי לבטל בקשות שהתיישנו.
2. הגדירו מפתח ו־`queryOptions` ב־`queries.ts`. כללו במפתח את מזהה האירוע, המכשיר, המסנן או מונח החיפוש שעליהם נשענת התוצאה. שאילתה התלויה בבחירה ממתינה עם `enabled`.
3. השתמשו באותה הגדרה גם בקומפוננטה וגם ב־prefetch. לדוגמה מתוך פיצ׳ר של תקריות.

```tsx
const report = useQuery(incidentQueries.report(incidentId))
const cache = useQueryClient()
const preload = (id: string) => cache.prefetchQuery(incidentQueries.report(id))
```

4. העלאה, מחיקה, הפעלת חקירה ושליחת שאלה מוגדרות ב־`mutations.ts`. חיפוש הוא query גם כשהתעבורה ב־POST. רעננו בהצלחה רק מפתחות מושפעים. דוגמה ב־`features/knowledge/mutations.ts`.
5. `Providers` יוצר לקוח יציב. ברירת המחדל היא 30 שניות עד התיישנות, 5 דקות לשמירת מידע לא פעיל וניסיון חוזר אחד בשגיאת רשת או שרת. אין ניסיון כתיבה חוזר אוטומטי. בחירה, טיוטה והגדלת מפה נשארות במצב התצוגה.
6. `features/incidents/stream.ts` משלב שורות SSE במטמון, מסיר כפילויות וסוגר חיבור בעת יציאה. יומן חלקי נטען מחדש כשפותחים את הפאנל. הרשימה בצד, התקרית הפתוחה וההרצה שלה נקראות מאותו מפתח. ‏`calls.ts` מזהה קריאה חדשה לפי מזהה התקרית ו־`opened_at`.

## מסד נתונים

ברירת המחדל היא `backend/relay.db`. `make setup` יוצר בו את כל הטבלאות, ו־`make dev` מעדכן אותן לפני כל הפעלה. טבלה או עמודה חדשה מוסיפים במיגרציה, ואחריה `make db-upgrade`. להפעלת PostgreSQL מקומי עם pgvector, ודאו ש־Docker פעיל והריצו מהשורש.

```sh
docker compose up -d --wait db
export DATABASE_URL=postgresql+psycopg://relay:relay@127.0.0.1:55432/relay
make db-upgrade
make dev
```

החיבור והסיסמה מיועדים לסביבה מקומית בלבד. הנתונים מאוחסנים ב־volume. לעצירת המסד הפעילו `docker compose stop db`. לחזרה לברירת המחדל הריצו `unset DATABASE_URL`. המיגרציה הראשונה מכינה את ההרחבה ב־PostgreSQL. החיפוש מבוסס מילים. אין הפקת embeddings בבסיס הנוכחי.

## בדיקות לפני מסירה

הריצו `make check`. לאחר מכן הריצו את השרת עם `DEMO=true GRAFANA_POLLING=false make dev` והפעילו `make e2e` בטרמינל נוסף. שגיאת טיפוסים אחרי שינוי API מחייבת בדיקת ההבדל במפרט והרצת `make types`.
