# מדריך פיתוח | Relay

## מבנה הפרויקט

```text
backend/app/
  main.py                  FastAPI + lifespan
  contracts/               Pydantic models and Protocols
  core/                    settings, wiring, telemetry, model, storage, errors
  modules/<domain>/        router.py, service.py, optional models.py
  data/                    recorded runs and starter documents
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
```

שרת אחד מחבר חמישה תחומים. הקריאות בין המודולים הן קריאות Python דרך ממשקים. פרטי HTTP מרוכזים בנתבים. שירות חיצוני יכול להיכנס דרך מחבר בתחום שלו.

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
| לשמור או לקרוא תוצאה | `core/archive.py` |
| להחזיר שגיאה צפויה | `NotFound`, ‏`InvalidInput` או `Unavailable` מ־`core/errors.py` |
| לבדוק בלי רשת | `recorded_telemetry` ו־`scripted_llm` מ־`tests/fakes.py` |

דוגמה עובדת לכל אלה נמצאת ב־`backend/tests/test_platform.py`.

לקוח המודל מאפשר ל־Anthropic להעביר למודל חלופי בקשה שהמודל הראשון סירב לה. כדי לבטל, הסירו את `fallbacks` ואת `betas` מ־`core/llm.py`.

### הגדרות

מעתיקים את `.env.example` ל־`.env` ומשנים רק מה שצריך. משתני סביבה מקבלים עדיפות, והקובץ לא עולה ל־Git. `API_PORT`, ‏`WEB_PORT`, ‏`API_HOST` ו־`TELEMETRY_DIR` מוגדרים בטרמינל. `make doctor` מציג מה זמין, ו־`GET /api/readiness` מחזיר את אותו מידע לשרת פעיל.

## הממשק בין האתר לשרת

האתר פונה לנתיבים יחסיים תחת `/api`. Next מעביר אותם ל־FastAPI. כל רשומת מטמון של תקרית מזוהה לפי מזהה התקרית, וכל יומן לפי מזהה ההרצה.

| שימוש | נתיבים עיקריים |
|---|---|
| רשימת התקריות | `GET /api/incidents`, נקרא מחדש כל 2 שניות. כולל את ההרצה האחרונה של כל תקרית |
| פתיחת תקרית | במקביל `GET /api/incidents/{id}/report`, `/api/incidents/{id}/snapshot` ו־`/api/topology?incident_id=…` |
| תצפיות | `GET /api/integrations` ו־`GET /api/devices/{device_id}?incident_id=…` |
| צ׳אט | `POST /api/chat` עם `incident_id`, `question`, `context` ו־`at_s` אופציונלי |
| הבדיקה הבאה | `POST /api/incidents/{incident_id}/next-check`. התשובה היא `Answer`. קריאות האופטיקה מדומות ונמצאות ב־`modules/agent/next_check.py` |
| צ׳אט על התשתית | `POST /api/chat/infrastructure` עם `question`. ‏`GET /api/logs` מחזיר את שורות הלוג של כל האתרים |
| מסמכים | `GET/POST /api/knowledge/documents`, מחיקה ב־`DELETE /api/knowledge/documents/{id}`, חיפוש ב־`POST /api/knowledge/search` |
| הפעלה | `POST /api/webhooks/grafana` או `POST /api/investigations` |
| מעקב | `GET /api/investigations/{run_id}/events` ואז `GET /api/investigations/{run_id}/stream?after=…` |

`telemetry_run_id` מזהה את ריצת המדידות. `Run.id` הוא המזהה הייחודי של חקירה ביישום. האירועים מקבלים `seq` עולה. בחיבור מחדש נלקח הגבוה מבין `after` ו־`Last-Event-ID`. בדמו יש התחלה, חמש בדיקות עם מחשבה (`agent.thinking`), התחלה וסיום, ולבסוף סיום או כשל. הסוכן מפיק את העדכונים ב־`AgentProvider.investigate`, ומודול התקריות ממספר ושומר אותם. ‏`Incident.status` הוא `open` או `resolved`; ‏״בחקירה״ נגזר מ־`latest_run.status`. התראת firing חדשה פותחת את התקרית, ו־resolved סוגרת אותה. הרצות ברקע תלויות בתהליך המקומי. עצירתו באמצע חקירה אינה מחדשת את העבודה. בהפעלה הבאה ההרצה מסומנת ככשל.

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

ברירת המחדל היא `backend/relay.db`. להפעלת PostgreSQL מקומי עם pgvector, ודאו ש־Docker פעיל והריצו מהשורש.

```sh
docker compose up -d --wait db
export DATABASE_URL=postgresql+psycopg://relay:relay@127.0.0.1:55432/relay
make db-upgrade
make dev
```

החיבור והסיסמה מיועדים לסביבה מקומית בלבד. הנתונים מאוחסנים ב־volume. לעצירת המסד הפעילו `docker compose stop db`. לחזרה לברירת המחדל הריצו `unset DATABASE_URL`. `make demo` תמיד בוחר SQLite. המיגרציה הראשונה מכינה את ההרחבה ב־PostgreSQL. החיפוש מבוסס מילים. אין הפקת embeddings בבסיס הנוכחי.

## בדיקות לפני מסירה

הריצו `make check`. לאחר מכן הריצו את השרת והפעילו `make e2e` בטרמינל נוסף. שגיאת טיפוסים אחרי שינוי API מחייבת בדיקת ההבדל במפרט והרצת `make types`. `make demo` לא טוען שינויים בשרת תוך כדי עבודה. לפיתוח משתמשים ב־`make dev`.
