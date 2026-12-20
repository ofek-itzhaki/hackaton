# מדריך פיתוח | Relay

## מבנה הפרויקט

```text
backend/app/
  main.py                  FastAPI + lifespan
  contracts/               Pydantic models and Protocols
  core/                    settings, database, dependency wiring
  modules/<domain>/        router.py, service.py, optional models.py
  mocks/                   deterministic providers and fixtures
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

## החלפת mock אחד

1. פתחו את החוזה ב־`backend/app/contracts`, את המימוש לדוגמה ב־`backend/app/mocks` ואת קובץ ההנחיות של התחום. חפשו את המתודות הנדרשות ב־Protocol ואת צורת הפלט במודלי Pydantic.
2. כתבו מחלקה בתחום שלכם והחזירו אותה מהפונקציה `build` ב־`modules/<domain>/service.py`. השאירו את החתימה הקיימת. החיבור כבר רשום ב־`core/dependencies.py`. אם צריך ספק חיצוני, הגדירו את הגדרותיו בצד השרת בלבד.
3. לדוגמה, לאחר מימוש ידע, הריצו `KNOWLEDGE_MODE=real make dev`. שאר התחומים ממשיכים עם נתוני דמה. בדקו את `/api/health`. אם נדרש SDK של סוכן, אפשר להתקין `cd backend && uv sync --frozen --extra agents`. ברירת המחדל אינה דורשת SDK.
4. בדקו עם ספק דמה מבודד. דוגמה ב־`backend/tests/test_relay.py` בפונקציה `test_one_provider_can_be_replaced`. לפני שילוב שינויים בחוזה הפעילו `make types`, `make test`, `make lint`. אחראי האינטגרציה מחדש את הטיפוסים לאחר המיזוג.

| משתנה | פרוטוקול | פרמטרים של build | תפקיד |
|---|---|---|---|
| AGENT_MODE | AgentProvider | settings, knowledge | דוח ותשובה עם ראיות |
| KNOWLEDGE_MODE | KnowledgeProvider | settings, db | קובץ, חיפוש ומחיקה |
| INTEGRATIONS_MODE | IntegrationProvider | settings | תצפיות שרת, מתג, אחסון ושער |
| TOPOLOGY_MODE | TopologyProvider | settings | המרת snapshot למכשירים וקשרים |
| INCIDENTS_MODE | IncidentProvider | settings, db | תקריות, הרצות ויומן |

כדי לשמור הגדרות בין הרצות אפשר להעתיק את `.env.example` ל־`.env` בשורש. משתני סביבה מקבלים עדיפות. לא מעלים את הקובץ ל־Git. `API_PORT` ו־`WEB_PORT` הם משתני shell של סקריפט ההרצה. ערך `MOCK_STEP_SECONDS` שולט במשך המדומה של כל בדיקה, 3 שניות כברירת מחדל.

## הממשק בין האתר לשרת

האתר פונה לנתיבים יחסיים תחת `/api`. Next מעביר אותם ל־FastAPI. כל רשומת מטמון של תקרית מזוהה לפי מזהה התקרית, וכל יומן לפי מזהה ההרצה.

| שימוש | נתיבים עיקריים |
|---|---|
| בחירת DC | `GET /api/datacenters` ואז `GET /api/incidents?datacenter_id=…` |
| פתיחת תקרית | `GET /api/incidents/{id}` ובמקביל `/api/incidents/{id}/report`, `/api/incidents/{id}/snapshot` ו־`/api/topology?incident_id=…` |
| תצפיות | `GET /api/integrations` ו־`GET /api/devices/{device_id}?incident_id=…` |
| צ׳אט | `POST /api/chat` עם `incident_id`, `question`, `context` ו־`at_s` אופציונלי |
| מסמכים | `GET/POST /api/knowledge/documents`, מחיקה ב־`DELETE /api/knowledge/documents/{id}`, חיפוש ב־`POST /api/knowledge/search` |
| הפעלה | `POST /api/webhooks/grafana` או `POST /api/investigations` |
| מעקב | `GET /api/incidents/{id}/runs`, `GET /api/investigations/{run_id}/events` ואז `GET /api/investigations/{run_id}/stream?after=…` |

`Incident.run_id` מתייחס להקלטת המדידות. `Run.id` הוא המזהה הייחודי של חקירה ביישום. האירועים מקבלים `seq` עולה. בחיבור מחדש נלקח הגבוה מבין `after` ו־`Last-Event-ID`. בדמו יש התחלה, חמש בדיקות עם מחשבה (`agent.thinking`), התחלה וסיום, ולבסוף סיום או כשל. הסוכן מפיק את העדכונים ב־`AgentProvider.investigate`, ומודול התקריות ממספר ושומר אותם. ‏`Incident.status` הוא `open` או `resolved`; ‏״בחקירה״ נגזר מ־`latest_run.status`. התראת firing חדשה פותחת את התקרית, ו־resolved סוגרת אותה. הרצות ברקע תלויות בתהליך המקומי. עצירתו באמצע חקירה אינה מחדשת את העבודה. בהפעלה הבאה ספק ה־mock מסמן את ההרצה ככשל.

בממשק שהועבר מהדמו יש שש עמדות ציוד במיקומים קבועים. לכל תרחיש נדרשים חמישה ממצאים לפי הסדר השפעה, שערים, מתגים, אחסון והחלטה. השחזור קורא דגימות 0, 3, 4, 7 ברשת ובשרת, ו־0, 1, 3 בתרחיש HA. שילוב נתונים חיים דורש התאמה לחוזה הזה או מעבר משותף לבחירת דגימות לפי זמן. מקור האמת לדוגמאות הוא `backend/app/mocks/fixtures`.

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
6. `features/incidents/stream.ts` משלב שורות SSE במטמון, מסיר כפילויות וסוגר חיבור בעת יציאה. יומן חלקי נטען מחדש כשפותחים את הפאנל. הרשימה ב־Runs והחיווי שלידה קוראים אותו מפתח.

## מסד נתונים

ברירת המחדל היא `backend/relay.db`. להפעלת PostgreSQL מקומי עם pgvector, ודאו ש־Docker פעיל והריצו מהשורש.

```sh
docker compose up -d --wait db
export DATABASE_URL=postgresql+psycopg://relay:relay@127.0.0.1:55432/relay
make db-upgrade
make dev
```

החיבור והסיסמה מיועדים לסביבה מקומית בלבד. הנתונים מאוחסנים ב־volume. לעצירת המסד הפעילו `docker compose stop db`. לחזרה לברירת המחדל הריצו `unset DATABASE_URL`. `make mock` תמיד בוחר SQLite. המיגרציה הראשונה מכינה את ההרחבה ב־PostgreSQL. החיפוש המדומה מבוסס מילים. אין הפקת embeddings בבסיס הנוכחי.

## בדיקות לפני מסירה

הריצו `make lint test build`. לאחר מכן הריצו את השרת והפעילו `make e2e` בטרמינל נוסף. שגיאת טיפוסים אחרי שינוי API מחייבת בדיקת ההבדל במפרט והרצת `make types`. אם שינוי לא מופיע ב־`make mock`, בדקו אם הוא בוצע בספק האמיתי שנטען רק ב־`make dev`.
