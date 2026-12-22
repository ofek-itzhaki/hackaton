# Relay | מתחילים כאן

Relay עוזרת לצוותי NOC ותשתיות להבין מה גרם לתקלה בדאטה סנטר ומה כדאי לבדוק עכשיו. אפשר לפתוח תקרית במפה, לשאול את Atlas על הממצאים ולהוריד דוח למסירת משמרת.

**כל חמשת חברי הצוות מתחילים באותה הרצה מקומית.** בלי הגדרות, Relay עובדת מול מערכות חיות: מדידות מהמעבדה ו־Grafana וחקירה עם המודל. עם `DEMO=true` האתר והשרת עובדים עם שלוש תקלות מוקלטות. אז אין צורך ב־Docker, במפתח API או בחיבור לציוד ול־Grafana.

## איך זה עובד

```mermaid
flowchart LR
    G[Grafana] -- אירועים --> M{שיוך לתקרית}
    M -- תקרית חדשה --> A[חקירה<br/>המודל בוחר כלים בלולאה]
    M -. אירוע שהצטרף באמצע .-> A
    A <--> T[(כלי קריאה<br/>מדידות · ידע · תקריות עבר · אירועים)]
    A --> R[דוח אחד עם המלצות]
```

1. **אירועים.** Grafana שולחת אירוע על כל חריגה. כל אירוע נשמר.
2. **שיוך.** אירוע חמור מחפש תקרית מהשעה האחרונה שהוא שייך אליה. אם יש כזו, הוא מצטרף. אם אין, הוא פותח תקרית חדשה. כך מתג שנופל ומייצר מאה אירועים הוא תקרית אחת.
3. **חקירה.** תקרית חדשה מתחילה חקירה לבד. המודל לא מקבל את המידע מראש. הוא בוחר כלי קריאה, קורא תוצאה ומחליט מה לבדוק אחר כך.
4. **הכוונה באמצע.** אירוע שמצטרף בזמן החקירה מגיע למודל בין שתי בדיקות, ויכול לשנות את כיוון החקירה.
5. **דוח.** בסוף יש דוח אחד: מה נמדד, מה החשד, מה לא נבדק ומה לעשות עכשיו.

**מה עובד היום:** קליטת התראות ושיוך לתקריות, חקירה לפי כללים קבועים על מדידות מוקלטות, הדוח והמסך. לולאת החקירה של המודל והכלים עדיין בפיתוח. הפירוט ב[ארכיטקטורת המודל](docs/architecture.md) וב[לוח הצוות](docs/tasks/README.md#איך-המערכת-עובדת).

### שיוך התראות עם Jev

כדי להפעיל את [TypeSafe Jev](https://api.typesafe.ai/docs), מגדירים `JEV_API_KEY` בקובץ `.env` ומפעילים מחדש את השרת. עם `DEMO=true` אפשר להשאיר `AGENT_ENGINE=rules`. בלי מפתח או כשהשירות לא זמין, השיוך משתמש בכללים מקומיים בלבד.

כשיש תקריות בטווח הזמן ואין התאמה ברורה לפי טביעת אצבע או רכיב, Relay שולחת ל־Jev את שם ההתראה, הזמן, הרכיב, השירות, הפורט והחומרה, ואת שמונה ההתראות האחרונות לכל מועמדת לכל היותר. Jev בוחר מזהה תקרית או `new`. אם הביטחון נמוך מהסף המתאים לגיל התקרית, ההתראה לא מצטרפת. רק התראה פעילה בחומרה `INCIDENT_SEVERITY` על רכיב מוכר יכולה לפתוח תקרית.

לבדיקה מקומית מריצים `make alert CASE=network` כשהשרת פועל. הבקשה כוללת אזהרה על מתג והתראה חמורה על שרת. קוראים את ההתראות לפי סדר הזמן, עם הסבר וציון לשיוך, דרך `GET /api/incidents/{incident_id}/alerts` לפי המזהה שהוחזר. הבדיקות ב־`backend/tests/test_matching.py` מדמות את תשובות Jev בלי גישה לרשת.

## 1. מפעילים את המערכת

<details>
<summary><b>הדרך הקצרה: סוכן קוד מתקין הכול מתיקייה ריקה</b></summary>

פותחים תיקייה ריקה בסוכן קוד, למשל Claude Code, ומדביקים את הפרומפט. הסוכן בודק מה מותקן, מוריד את הפרויקט, מתקין, יוצר את טבלאות המסד ומפעיל. הוא שואל לפני כל התקנה במחשב.

```text
Set up Relay on this computer, from this empty folder to the product running in my browser.
Explain each step to me in plain Hebrew, in one or two lines.

1. Check what is installed: git, make, uv, Node.js 22 or 24, and pnpm 10. Show me the result as a short list.
   For each missing tool, tell me the install command for my system and wait for my OK before you run it.
   Never use sudo without asking. On Windows, work inside WSL and tell me if WSL is missing.
2. Clone https://github.com/ofek-itzhaki/hackaton.git into this folder and work inside it.
   If git asks me to sign in, stop and tell me exactly what to do.
3. Read README.md and AGENTS.md before you run anything.
4. Run `make setup`. It installs the dependencies and creates the database tables in backend/relay.db.
   If it fails, show me the error, fix the cause and run it again. Do not skip a step.
5. Run `DEMO=true make dev` in the background. Wait until http://127.0.0.1:8010/api/health answers with "status": "ok"
   and http://127.0.0.1:3000 loads. If a port is taken, use `DEMO=true API_PORT=8011 WEB_PORT=3011 make dev`.
6. Run `make doctor` and tell me what it reports.
7. Open the incident "Slow writes on path A" in the browser, or tell me to open it, and confirm that the map shows six devices.

Rules:
- With DEMO=true the product runs offline. Do not create .env, do not ask me for keys, and do not connect to anything outside this computer except to download the tools and the project.
- Do not change the code and do not commit anything.
- If a step fails twice, stop and tell me what you tried.

When you finish, tell me the address to open, how to stop the product and how to start it again, and anything that does not work.
```

</details>


פתחו טרמינל בתיקייה שמכילה את `Makefile`, את `backend` ואת `frontend`. אם קיבלתם את `relay-starter.zip`, חלצו אותו ופתחו את התיקייה `relay` שבתוכו.

**לפני ההרצה הראשונה** ודאו שיש לכם Make, ‏[uv](https://docs.astral.sh/uv/getting-started/installation/), ‏[Node.js](https://nodejs.org/en/download) בגרסה 22 או 24 ו־[pnpm](https://pnpm.io/installation) בגרסה 10. הפרויקט מוגדר ל־Python 3.11. הפקודות מיועדות ל־macOS או Linux. ב־Windows השתמשו בטרמינל של WSL עם הכלים מותקנים בתוכו.

<details>
<summary>איך בודקים מה כבר מותקן?</summary>

הריצו כל שורה בנפרד. אם פקודה חסרה, ראו את סעיף התקלות בהמשך.

```sh
make --version
uv --version
node --version
pnpm --version
```

</details>

**בפעם הראשונה** הריצו את שתי הפקודות הבאות לפי הסדר. ההתקנה דורשת חיבור לאינטרנט. `make setup` מתקין את התלויות ויוצר את טבלאות המסד ב־`backend/relay.db`.

```sh
make setup
DEMO=true make dev
```

`DEMO=true` מפעיל את ההדגמה: מדידות מוקלטות, הסבר לפי כללים קבועים ושלוש תקריות לדוגמה, בלי רשת. בלי ההגדרה Relay עובדת מול המעבדה והמודל, כמו שמתואר ב[מחברים מדידות חיות ומודל](#מחברים-מדידות-חיות-ומודל).

השאירו את הטרמינל פתוח. כשהשרתים מוכנים, פתחו את **[Relay בדפדפן](http://127.0.0.1:3000)**. בהפעלה הראשונה המערכת מכניסה למסד את מיפוי השירותים, ועם `DEMO=true` גם נוהל והיסטוריה לדוגמה ושלוש תקריות. הפעלה בלי `DEMO=true` מסירה מהמסד את הנוהל וההיסטוריה לדוגמה.

**בפעמים הבאות** מספיק להריץ `DEMO=true make dev`, או לכתוב `DEMO=true` בקובץ `.env` ולהריץ `make dev`. לעצירה לחצו `Ctrl+C` בטרמינל שבו הפעלתם את המערכת.

## 2. מוודאים שהכול עובד

1. בחרו ברשימה שבצד את התקרית **Slow writes on path A**. כל תקרית היא שיחה נפרדת עם Atlas. במפה יופיעו שישה רכיבים ולצדה הצ׳אט של Atlas.
2. לחצו על **SW-01** ושאלו בצ׳אט ״האם צריך להגיע פיזית?״. חפשו בתשובה את ההמלצה להתחיל בבדיקה מרחוק.
3. לחצו על **Start** בצ׳אט. אם התקרית כבר נבדקה, פתחו **Details** ולחצו על **Check again**. בתוך כמה שניות תראו את שלבי הבדיקה ואת ההודעה **5 checks complete**. פירושה שהחקירה הסתיימה. את מצב השירות בודקים לפי המדידות בדוח.
4. פתחו **Report** כדי לראות את הסיכום ולהוריד אותו.

לשאלה כללית על הלוגים של כל האתרים לחצו על **New chat** בראש הרשימה.

המפה משחזרת את האירוע בקצב משלה. הצ׳אט מציג את הבדיקה הנוכחית, ו־**Knowledge** את כל הבדיקות שהסתיימו. אפשר גם לפתוח את [בדיקת הבריאות](http://127.0.0.1:8010/api/health) ולוודא שהשדה `status` הוא `ok`.

## 3. בוחרים את המשימה הראשונה

פתחו את דף המשימות שלכם ואת ההנחיות המקושרות אליו. [לוח הצוות](docs/tasks/README.md) מרכז את זמני החיבור וההדגמה. ב־[AGENTS.md](AGENTS.md) תמצאו מי אחראי לכל תיקייה.

| פיצ׳ר ודף משימות | איפה מתחילים בקוד | מה בודקים קודם |
|---|---|---|
| 1 · [מאירועים לתקרית אחת](docs/tasks/01-alerts.md) | [קליטת התראות](backend/app/modules/incidents/router.py) ו־[רשימת התקריות](frontend/src/features/incidents/Sidebar.tsx) | האם שתי התראות על אותה תקלה מופיעות כתקרית אחת? |
| 2 · [המדידות](docs/tasks/02-measurements.md) | [מחברי המדידות](backend/app/modules/integrations/) ו־[מסך ההשוואה](frontend/src/features/investigation/Samples.jsx) | האם רואים 240 מילישניות גם אחרי שהתקלה חלפה? |
| 3 · [החקירה החיה](docs/tasks/03-investigation.md) | [הסוכן](backend/app/modules/agent/) ו־[כרטיס החקירה](frontend/src/features/incidents/LiveRun.tsx) | האם כל בדיקה מופיעה כשהיא קורית? |
| 4 · [המסקנה, הדוח והמפה](docs/tasks/04-report.md) | [המפה](backend/app/modules/topology/service.py) ו־[המסך](frontend/src/features/investigation/Workspace.tsx) | האם תקרית נפתחת גם בלי דוח ובלי מדידות? |
| 5 · [ידע ושיחה](docs/tasks/05-chat.md) | [שירות הידע](backend/app/modules/knowledge/service.py) ו־[מסך הידע](frontend/src/features/knowledge/KnowledgePanel.tsx) | האם מסמך ששויך לתקרית אחת מופיע רק בתשובות שלה? |

לצפייה בממשקי השרת פתחו את [Swagger](http://127.0.0.1:8010/docs). לפני שמוסיפים פיצ׳ר קראו את [מדריך הפיתוח](docs/development.md). איך המודל חוקר ואילו כלים יש לו מתואר ב[ארכיטקטורת המודל](docs/architecture.md). הממשק הפעיל נמצא ב־`frontend/`. אם יש אצלכם גם תיקיית `demo/`, היא מכילה אבטיפוס נפרד.

![מפת החקירה והצ׳אט של Atlas](docs/preview.png)

## אם משהו לא עובד

| מה רואים | מה עושים |
|---|---|
| `No rule to make target 'setup'` | עברו לתיקייה שבה נמצא `Makefile` ונסו שוב. |
| חסרה הפקודה `make` | ב־macOS הריצו `xcode-select --install`. ב־Ubuntu אפשר להתקין באמצעות `sudo apt install make`. |
| `command not found` | התקינו את הכלי החסר לפי הקישורים למעלה ופתחו טרמינל חדש. אם Node.js מותקן וחסר רק pnpm, הריצו `npm install -g pnpm@10.24.0`. |
| חסר Python מתאים | הריצו `uv python install 3.11` ואחר כך `make setup`. |
| חסרה התיקייה `backend/.venv` או הפקודה `next` | ודאו ש־`make setup` הסתיים בהצלחה בשתי התיקיות. |
| הפורט תפוס | הריצו `API_PORT=8011 WEB_PORT=3011 make dev` ופתחו את [האתר החלופי](http://127.0.0.1:3011). |
| מופיע `Cannot reach Relay API` | בדקו את כתובת הבריאות, חפשו שגיאה בטרמינל ולחצו **Retry** כשהשרת מוכן. |
| `table … has no column` או `no such table` | המסד המקומי נוצר מגרסה ישנה. הריצו `make setup`. אם זה לא עוזר, מחקו את `backend/relay.db` והריצו `make setup` שוב. |

## מדגימים חקירה אוטומטית

לחצו על **Simulate call** בתחתית הרשימה. כדי לשלוח את ההתראות ש־Grafana שולחת בתקלת רשת, השאירו את האתר פתוח ובטרמינל שני, מאותה תיקייה, הריצו:

```sh
make alert CASE=network
```

תקבלו מזהה לכל הרצה. בתוך כשתי שניות הקריאה נכנסת לראש הרשימה. Atlas עף אליה, קורא אותה, חוזר לצ׳אט שלה ומתחיל לבדוק. כרגע ההתראות האלה משויכות תמיד ל־INC-0043 ופותחות שתי חקירות. [משימות 1.1 ו־1.2](docs/tasks/01-alerts.md) מתקנות את זה.

### שלושה תרחישים להשוואה

שלוש התקריות האלה קיימות רק עם `DEMO=true`.

| תקרית | מה רואים | מה בודקים בהמשך |
|---|---|---|
| INC-0043 · רשת | כתיבה של 240 מול 5 מילישניות, 180 שגיאות CRC חדשות ועיבוד של 3 מילישניות באחסון | את הקישור של SW-01. הגורם הפיזי עדיין לא ידוע |
| INC-0044 · יתירות | CP-01 פעיל, CP-02 למטה ושתי הכתיבות תקינות | את זמינות שער הגיבוי ואת חזרת הסנכרון |
| INC-0045 · שרת | אותה האטה בכתיבה, 235 מילישניות המתנה מקומית ב־SRV-01 ואפס שגיאות CRC חדשות | את העומס המקומי בשרת |

דרך **Investigation menu → Sources & servers** אפשר לראות את שני השרתים לצד ששת הרכיבים במפה.

**Knowledge** מציג את המסמכים והמדידות שהשיחה השתמשה בהם. כדי להוסיף מסמך, לחצו שם על **All documents** והעלו קובץ Markdown עם השורה ״zebraprobe צוות 17״. חפשו `zebraprobe` ושאלו עליו בצ׳אט. מסמך מקומי משתתף בחיפוש בתקרית שנבחרה בלבד. בחירה ב־**All incidents** משתפת אותו בין התקריות.

## מחברים מדידות חיות ומודל

האתר מבוסס על Next.js ו־TanStack Query. שרת FastAPI מקבל את ההתראה, חוקר ברקע ומשדר את השלבים לאתר. שתי הגדרות ב־`.env` קובעות מה חי. בלי `DEMO=true` ברירת המחדל היא `live` ו־`llm`, והשרת מסרב לעלות עם `recorded` או `rules`. עם `DEMO=true` ברירת המחדל היא `recorded` ו־`rules`, וכל צירוף מותר:

| הגדרה | עובד עכשיו | עדיין לפיתוח |
|---|---|---|
| `MEASUREMENTS` | `recorded` — מדידות מוקלטות, בלי רשת, רק עם `DEMO=true`. ‏`live` — שרתים ומתגים וכן מדידות ממוקדות לשערים ולאחסון לפי הרכיב בהתראה | |
| `AGENT_ENGINE` | `rules` — הסבר לפי כללים קבועים, רק עם `DEMO=true` | `llm` — חקירה עם מודל של Anthropic |

עם `DEMO=true` התראה שמכילה את התווית `incident_id` מצטרפת לתקרית הזו ושולטת בסטטוס שלה. בלי ההדגמה התווית לא משפיעה, וההתראה משויכת כמו כל התראה אחרת.

### פתיחת כרטיסים ב־ServiceNow

[מדריך החיבור ל־ServiceNow](docs/servicenow.md) כולל את הגדרות OAuth, משתני הסביבה, מיפוי הצוותים ובדיקת כרטיס מקצה לקצה.

במצב `DEMO=true` עם `AGENT_ENGINE=rules` אין צורך במפתח למודל. הגדירו ב־`.env` את `SNOW_ENABLED=true`, שם הסביבה, פרטי OAuth ומיפוי `SNOW_GROUPS` לפי `.env.example`. בחרו `SNOW_SOURCE` שונה לכל מסד נתונים. גם חקירות על מדידות מוקלטות יכולות לפתוח כרטיס אמיתי. `SNOW_ENABLED=false` משבית את השליחה.

בסיום חקירה של תקרית פתוחה, Relay משתמש במסקנה כדי לבחור את קבוצת היעד. ב־`SNOW_GROUPS` הגדירו את ה־sys_id של כל צוות.

| מדידה מכריעה במצב rules | צוות | מפתח בהגדרות |
|---|---|---|
| עלייה במונה CRC, פורט מושבת או שער FW במצב down | רשתות | `network` גם לסיווג `ha` |
| השהיית כתיבה בתוך NetApp מעל 50 מ״ש או ממשק אחסון במצב down | אחסון | `storage` |
| המתנה מקומית ב־SRV-01 בזמן כתיבה איטית | DC | `server` |

במצב חי נבדקות גם מדידות Check Point כאשר הרכיב שפתח את התקרית מתחיל ב־`CP-`, `FW-` או `FIREWALL`, ומדידות NetApp עבור `NA-` או `NETAPP`. אין כרגע הקלטת תקלת אחסון במאגר. כשיש כמה תחומי תקלה, אין ראיה מכריעה או חסר מיפוי, לא נפתח כרטיס. במדידות חיות חוסר ברכיבים מתחום אחר מופיע בדוח ואינו חוסם ניתוב.

שיוך האירועים לתקרית עדיין לפיתוח. הספים שלו כבר מוגדרים: `INCIDENT_SEVERITY` קובע איזו חומרה פותחת תקרית, ו־`MATCH_NEAR_S`, ‏`MATCH_NEAR_CONFIDENCE`, ‏`MATCH_FAR_S` ו־`MATCH_FAR_CONFIDENCE` קובעים כמה ביטחון נדרש כדי שאירוע יצטרף לתקרית קיימת.

כדי להתחיל לעבוד עם המעבדה, שכפלו את [הריפו שלה](https://gitlab.com/nasa-team/hackaton-simulations) ליד התיקייה של Relay. אפשר גם להגדיר את `TELEMETRY_DIR` למיקום אחר.

```sh
make telemetry
```

כתבו בטרמינל שנפתח `start network` והקישו Enter. בלי Grafana תופיע ההודעה `OTLP batch dropped`, והמדידות ימשיכו לעבוד. בטרמינל נוסף בדקו מה זמין:

```sh
make doctor
```

למודל אפשר להתחבר עם `ant auth login` דרך חשבון Claude Console, או לשמור מפתח ב־`LLM_API_KEY` בקובץ `.env`. אם Claude Code מזהיר שההתחברות שלו עומדת לפוג, הריצו בו קודם `/login`. אחרת הוא עלול לעבור לחשבון ה־Console ולחייב אותו.

## מה נשמר

מסמכים, תקריות, הרצות, מדידות ודוחות נשמרים ב־SQLite בקובץ `backend/relay.db`. שלושת מסמכי הדוגמה משוחזרים בהפעלה אם נמחקו. השיחה והערות מסירת המשמרת מתאפסות במעבר בין תקריות.

**השתמשו בנתוני מעבדה בלבד.** המערכת שומרת טקסט גלוי ואין בה הזדהות משתמשים. אם השרת נגיש ממחשב אחר, הגדירו `WEBHOOK_TOKEN`.

## פקודות לפיתוח ולבדיקות

| פקודה | מתי משתמשים בה |
|---|---|
| `make setup` | בהתקנה הראשונה, אחרי שינוי בקובצי הנעילה ואחרי מיגרציה חדשה. מתקין תלויות ויוצר את טבלאות המסד |
| `make doctor` | לבדיקה אם המסד, המדידות והמודל זמינים |
| `make telemetry` | להפעלת מדידות חיות במחשב המקומי |
| `make alert CASE=server` | לשליחת ההתראות של תקלה אחת: `network`, ‏`server`, ‏`ha` או `port` |
| `make check` | לפני מיזוג. מריץ `lint`, ‏`test` ו־`build` |
| `make dev` | לעבודה יומיומית, עם ההגדרות שב־`.env` |
| `make lint` ו־`make test` | לפני מסירה, לבדיקת הקוד, הטיפוסים ובדיקות Python ו־Vitest |
| `make types` | אחרי שינוי בחוזה, לחידוש OpenAPI וטיפוסי TypeScript |
| `make build` | לבניית האתר לפריסה |
| `make db-upgrade` ו־`make seed` | לעדכון המסד המוגדר ולהוספת מסמכי דוגמה חסרים |
| `make e2e` | לבדיקות דפדפן מול שרת דמו פעיל. הבדיקות יוצרות הרצות ומסמך זמני |

לבדיקות דפדפן הפעילו `DEMO=true GRAFANA_POLLING=false make dev` ובטרמינל שני הריצו את הפקודות הבאות. התקנת Chromium נדרשת פעם אחת לכל גרסה של הדפדפן ש־Playwright מבקש.

```sh
pnpm --dir frontend exec playwright install chromium
make e2e
```

אם כבר מותקן Chrome, אפשר להגדיר את `RELAY_CHROMIUM` לנתיב קובץ ההפעלה. לדוגמה, ב־macOS עם ההתקנה הרגילה אפשר להריץ ישירות את הפקודה הבאה.

```sh
RELAY_CHROMIUM="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" make e2e
```

אם האתר פועל בפורט אחר, הגדירו גם `RELAY_TEST_URL` לכתובת שלו.
