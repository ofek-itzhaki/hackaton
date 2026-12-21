# חיבור Relay ל־ServiceNow

בסיום חקירה של תקרית פתוחה, ה־backend של Relay בודק אם יש מסקנה מבוססת מדידה שמשויכת לצוות אחד. אם כן, הוא מחפש כרטיס קיים ופותח Incident ב־ServiceNow רק אם אין התאמה. גוף הכרטיס הוא הגרסה הקריאה של הדוח שנשמר ב־Relay.

**במצב `rules` אין צורך במפתח AI.** נדרשים פרטי הזדהות ל־ServiceNow וגישה יוצאת ב־HTTPS מהשרת. אין צורך לחשוף את Relay לאינטרנט. החיבור חד־כיווני ואינו מסנכרן עדכונים או סגירת כרטיסים.

## 1. מה צריך להכין

אם ה־Instance והחיבור כבר מוגדרים בקובץ `.env` המקומי, דלגו לסעיף 3. כדי לחבר סביבת פיתוח אחרת, התחילו כאן.

1. היכנסו ל־[ServiceNow Developer](https://developer.servicenow.com/) ובחרו **Request instance**. סביבת PDI מיועדת ללמידה ולניסויים עם נתוני מעבדה. ראו [תנאי וסייגי השימוש ב־PDI](https://developer.servicenow.com/print_page.do?category=now-platform&identifier=pdi_faq&module=guide&release=yokohama).
2. ב־**User Administration → Groups** צרו או בחרו שלוש קבוצות פעילות שזמינות בשדה **Assignment group** של Incident. העתיקו מכל רשומה את **Copy sys_id**. כל מזהה מכיל 32 ספרות הקסדצימליות. ודאו שחברי הקבוצות מתאימים לסביבה שלכם.
3. ב־**User Administration → Users** הגדירו משתמש מכונה פעיל, למשל `relay.integration`, עם **Web service access only**. בסביבת המעבדה נבדק התפקיד `sn_incident_write` עם קריאה בירושה. ודאו שיש גישה לקריאה וליצירה בטבלת `incident` ולשדות `sys_id`, `correlation_id`, `assignment_group`, `short_description` ו־`description`. אין צורך לתת למשתמש האינטגרציה תפקיד מנהל.
4. ב־`sys_properties.list` בדקו שהמאפיין `glide.oauth.inbound.client.credential.grant_type.enabled` מוגדר כערך בוליאני `true`. ראו [הגדרת Client Credentials](https://www.servicenow.com/docs/r/platform-security/authentication/create-cc-sys-prop.html).
5. ב־**System OAuth → Inbound Integrations → New integration** בחרו **OAuth - Client credentials grant**. הגדירו שם `Relay Integration`, ספק `Relay` ובשדה **OAuth application user** בחרו במשתמש המכונה.
6. צרו ובחרו Auth Scope בשם `relay_incidents`. בחרו **Table API** והפעילו **Allow access only to APIs in selected scope**. נדרשות פעולות GET ו־POST. הגדרת Scope עשויה להשפיע על לקוחות OAuth אחרים באותה סביבה. בסביבה משותפת בדקו זאת עם המנהל לפני שינוי. ראו [הגדרות הרשאה ל־REST API](https://www.servicenow.com/docs/r/platform-security/authentication/configure-rest-api-auth-scope.html).
7. שמרו את היישום והעתיקו את **Client ID** ואת **Client secret** לקובץ המקומי או למנהל סודות של השרת. שמרו את הסוד מחוץ ל־Git, ל־frontend, ללוגים ולצ׳אט.

## 2. הגדרת Relay

ה־backend קורא את [קובץ הדוגמה](../.env.example) רק אחרי שמעתיקים אותו לקובץ בשם `.env` בשורש המאגר, לצד ה־README. משתני סביבה של התהליך גוברים על הקובץ. להרצה ראשונה ב־PowerShell משורש המאגר, בלי לדרוס הגדרות קיימות, הריצו

```powershell
if (-not (Test-Path -LiteralPath .env)) {
    Copy-Item -LiteralPath .env.example -Destination .env
}
git check-ignore .env
```

החליפו את הסימונים בסוגריים משולשים בערכים מהסביבה שלכם. אין להדביק את הדוגמה מעל קובץ פעיל. את `SNOW_GROUPS` כתבו בשורה אחת.

```dotenv
DEMO=true
AGENT_ENGINE=rules
MEASUREMENTS=recorded
GRAFANA_POLLING=false
CLASSIFY_LOG_EVENTS=false
SNOW_ENABLED=true
SNOW_INSTANCE=<instance-name>
SNOW_SOURCE=relay-local
SNOW_CLIENT_ID=<client-id>
SNOW_CLIENT_SECRET='<client-secret>'
SNOW_SCOPE=relay_incidents
SNOW_TOKEN=
SNOW_GROUPS={"network":"<network-sys-id>","server":"<dc-sys-id>","storage":"<storage-sys-id>"}
```

| משתנה | משמעות |
|---|---|
| `SNOW_INSTANCE` | רק החלק שלפני `.service-now.com`, בלי כתובת מלאה |
| `SNOW_SOURCE` | מזהה קבוע וייחודי לכל מסד Relay. עד 40 אותיות לטיניות, ספרות, מקף או קו תחתון. שינוי שלו עלול לגרום לכרטיס כפול |
| `SNOW_CLIENT_ID`, `SNOW_CLIENT_SECRET`, `SNOW_SCOPE` | פרטי יישום OAuth. Relay מבקש אסימון לפי הצורך ומחדש אותו בבקשה הבאה כשנותרה פחות מדקה לתוקפו |
| `SNOW_TOKEN` | חלופה זמנית. אם משתמשים בה, משאירים את מזהה הלקוח והסוד ריקים ומזינים אסימון בלי הקידומת `Bearer`. פרטי לקוח מלאים מקבלים עדיפות |
| `SNOW_GROUPS` | מיפוי ממסקנה למזהה קבוצה. `ha` תמיד משתמש במפתח `network`, גם אם נשאר מפתח `ha` בקובץ ישן |
| `SNOW_ENABLED` | `false` משבית את השליחה. אחרי שינוי ההגדרות הפעילו מחדש את השרת |

הגדרות Grafana וסיווג הלוגים כבויות בדוגמה כדי לבודד את הבדיקה. הן אינן דרישה לחיבור. `LLM_API_KEY`, `JEV_API_KEY` ו־`EMBEDDING_API_KEY` אינם נדרשים לבדיקה הזאת.

## 3. הפעלה ובדיקה ב־Windows

נדרשים Python בגרסה נתמכת בפרויקט ו־uv להתקנה ראשונית. בפרויקט מוגדרת גרסת Python 3.11. משורש המאגר הריצו

```powershell
Set-Location backend
if (-not (Test-Path .\.venv\Scripts\python.exe)) { uv sync --frozen }
$env:PYTHONUTF8 = "1"
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

פתחו חלון PowerShell נוסף ובדקו את מצב השרת. נקודת הקצה של הבריאות בודקת את Relay בלבד.

```powershell
$api = "http://127.0.0.1:8010/api"
Invoke-RestMethod "$api/health"
$incidents = Invoke-RestMethod "$api/incidents"
$incidents | Format-Table id, status, title
```

**הבדיקה הבאה יכולה ליצור כרטיס אמיתי גם עם מדידות מוקלטות.** השתמשו רק בסביבת בדיקה. עבור `rules` או `recorded` נדרש `DEMO=true`. מצב זה מאפשר גם להתראות לקבוע תקרית באמצעות התווית `incident_id`. כבו את השליחה באמצעות `SNOW_ENABLED=false` אם אינכם רוצים לפתוח כרטיס. במסד מעבדה חדש עם `MEASUREMENTS=recorded` בחרו ב־`INC-0043` לתרחיש רשת או ב־`INC-0044` לתרחיש HA. ודאו שהאירוע פתוח. `INC-0045` מתחיל כאירוע סגור.

```powershell
$caseId = "INC-0043"
$case = Invoke-RestMethod "$api/incidents/$caseId"
if ($case.status -ne "open") { throw "Select an open incident" }
$run = Invoke-RestMethod -Method Post -Uri "$api/investigations" -ContentType "application/json" -Body (@{incident_id=$caseId} | ConvertTo-Json)
$deadline = (Get-Date).AddMinutes(3)
do {
    Start-Sleep -Seconds 2
    $events = Invoke-RestMethod "$api/investigations/$($run.id)/events"
    $last = $events[-1].type
} until ($last -in @("investigation.completed","investigation.failed") -or (Get-Date) -gt $deadline)
if ($last -ne "investigation.completed") { throw "Investigation failed or timed out" }
$report = Invoke-RestMethod "$api/incidents/$caseId/report"
if ($report.run_id -ne $run.id) { throw "A different report is displayed" }
$report | Select-Object status, scenario, run_id
$report.findings | Format-Table title, text -Wrap
```

ב־**Incident → All** חפשו לפי **Correlation ID** את `relay-local:INC-0043` או את הצירוף המתאים של `SNOW_SOURCE` ומזהה האירוע. השליחה מתחילה אחרי שמירת הדוח וסיום החקירה, ולכן ייתכן עיכוב. ודאו שקיים כרטיס אחד, שקבוצת היעד נכונה ושב־**Description** מופיעים הממצאים, המסקנה, ההמלצה או מצב ההתאוששות והבדיקות החסרות. הרצה חוזרת של אותה חקירה אמורה להשאיר כרטיס אחד. הכרטיס הקיים אינו מתעדכן בדוח חדש.

## 4. איך נקבע הצוות

| מדידה מכריעה במצב rules | סיווג | קבוצה |
|---|---|---|
| עלייה במונה CRC או פורט במתג במצב down | `network` | Network |
| שער FW או חבר HA במצב down | `ha` | Network |
| השהיית כתיבה בתוך NetApp מעל 50 מ״ש או ממשק אחסון במצב down | `storage` | Storage |
| המתנה מקומית ב־SRV-01 בזמן כתיבה איטית | `server` | DC |

במצב `live` הגדירו גם את `TELEMETRY_URL` של שרת המדידות. עבור רכיב פותח שמתחיל ב־`CP-`, `FW-` או `FIREWALL` נבדק גם Check Point. עבור `NA-` או `NETAPP` נבדק גם האחסון. במאגר אין הקלטת אירוע NetApp מוכנה. אפשר לבדוק את התרחיש עם מדידות מדומות בבדיקות האוטומטיות בסעיף 5.

כאשר כמה תחומים מצביעים על תקלה, אין מדידה מכריעה או חסר מיפוי, לא ייווצר כרטיס. במצב `rules` חי דוח חלקי עשוי להספיק אם החוסרים הם ברכיבים מתחום אחר. במצב `llm` נדרשת חקירה מלאה עם ראיה מכריעה וגישה למודל.

## 5. פתרון תקלות

| סימן | מה לבדוק |
|---|---|
| אין כרטיס | בדקו שהאירוע פתוח, שההרצה האחרונה הסתיימה ושהדוח כולל מסקנה נתמכת. בדקו גם את `SNOW_ENABLED` ואת מיפוי הקבוצות |
| 401 או שגיאת OAuth | בדקו שה־Instance ער, שהלקוח פעיל ושהסוד, ה־Scope ומשתמש המכונה מתאימים |
| 403 | בדקו הרשאות בטבלה ובשדות, גישת GET ו־POST והקצאת Table API ל־Scope |
| `Ticket delivery unconfirmed` או `Ticket delivery failed` | חפשו קודם לפי Correlation ID. אם הכרטיס לא נמצא, תקנו את החיבור והריצו חקירה נוספת. אין תור ניסיונות חוזרים אוטומטי |
| חשש לכפילויות | החיפוש משתמש ב־Correlation ID ובנעילה מקומית לתהליך. בהרצה של כמה שרתים במקביל אין הבטחת ייחודיות בצד ServiceNow |

להרצת בדיקות מקומיות מול שירותים מדומים בלבד, מתוך `backend` הריצו

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_rules_ticketing.py tests/test_live.py tests/test_agent.py
```

קוד רלוונטי למפתחים נמצא ב־[הגדרות](../backend/app/core/config.py), [כללי ההכרעה](../backend/app/modules/agent/rules.py), [סיום החקירה](../backend/app/modules/incidents/investigation.py) ו־[שליחת הכרטיס](../backend/app/core/ticketing.py). החיבור משתמש ב־`POST /oauth_token.do` וב־GET ו־POST אל [Table API](https://www.servicenow.com/docs/r/api-reference/rest-apis/c_TableAPI.html) בנתיב `/api/now/table/incident`.
