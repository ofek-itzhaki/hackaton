# 01 | מאירועים לתקרית אחת

**התוצר** — אירוע פותח תקרית אחת שמופיעה באתר לבד. אירועים קשורים מצטרפים אליה, גם באמצע החקירה, והיא נסגרת רק אחרי התאוששות או סגירה ידנית.

הזרימה המלאה נמצאת ב[לוח הצוות](README.md#איך-המערכת-עובדת). בקוד אירוע נקרא `Alert`.

[לוח הצוות](README.md) · הנחיות לסוכן הקוד: [תקריות](../../backend/app/modules/incidents/AGENTS.md) · [אתר](../../frontend/AGENTS.md)

## במילים פשוטות

את/ה דלת הכניסה. קורית תקלה, ואף אחד לא לוחץ על כלום. באתר מופיעה תקרית חדשה, והחקירה כבר רצה.

תקלה אחת גורמת לעשרות אזעקות. כשמתג נופל, כל מה שמחובר אליו צועק. הכונן צריך לראות תקרית אחת עם כל האזעקות בתוכה, ולדעת למה כל אחת שויכה אליה. ושקט באזעקה לא אומר שהבעיה נפתרה.

**נראה טוב כאשר**

- תקלה אחת היא שורה אחת ברשימה.
- התראה לא מוכרת נשמרת ונראית, ולא נעלמת.
- ברור למה התקרית נסגרה, ומתי.

**לא מתקבל**

- שתי חקירות על אותה תקלה.
- תקרית שנסגרה כי הניטור הפסיק לעבוד.
- התראה שנדבקה לתקרית לא קשורה.

## פרומפט להתחלה

מדביקים בשיחה חדשה של סוכן הקוד, מתוך תיקיית הפרויקט. אפשר להמשיך איתו בעברית.

```text
I own "from alert to incident" in Relay, from the server to the screen. You write the code, and I review it and try it in the product.

Read AGENTS.md, frontend/AGENTS.md, docs/tasks/01-alerts.md and backend/app/modules/incidents/ (AGENTS.md, router.py, investigation.py, service.py, models.py), scripts/alert.py, frontend/src/features/datacenters/ and frontend/src/features/incidents/RunPanel.tsx.

The result we want:
A fault happens and nobody touches the product. One incident appears in the list, with all its alerts, and one investigation starts.

Keep in mind:
- Real alerts have no incident_id. Today they all land on INC-0043, which is wrong.
- The contracts are ready in contracts/incidents.py: StoredAlert, AlertLog, AlertMatcher, AlertMatch. I implement AlertLog in alerts.py and AlertMatcher in matching.py.
- The limits come from MATCH_* and INCIDENT_SEVERITY in core/config.py. No number of minutes or percent is written in the code.
- A hundred alerts of one fault must not cause a hundred model calls. Match by structure first.
- The demo and the browser tests send incident_id. That path must keep working.
- A "resolved" alert is not proof of recovery. Only healthy measurements are.
- Tell me before you change IncidentProvider, because others use it.

How we work:
1. Start with task 1.1 only. Read the server and the screen code it touches. Then tell me in plain Hebrew, in up to five lines, what I will see on the screen and what changes on each side. Wait for my OK.
2. Build one thin path first: contract, server, screen. Add a failing test for the main behaviour before the code that makes it pass.
3. A task is done only when I can see it in the browser. If only one side works, say so and continue.
4. If the page and the code disagree, or a decision is missing, stop and ask. Do not guess.
5. Run `make check`, and `make e2e` if the screen changed. Go over the definition of done line by line and say what you could not check.
6. Give me the exact steps to try it. Do not commit and do not start the next task until I say so.
```

## המשימות

**מה כבר עובד** — קליטת התראות עם אימות, מניעת כפילות, שמירת צעדי החקירה ורשימות שמתרעננות כל 4 שניות. `make alert` שולח את אותן התראות ש־Grafana שולחת. החוזים, טבלת `alerts` עם `confidence` ו־`seen_by`, וההגדרות `MATCH_*` כבר קיימים, ועדיין שום קוד לא משתמש בהם.

**אם הזמן קצר** — מדגימים עם `make alert` במקום Grafana, וסוגרים תקרית ידנית.

### 1.1 התראה פותחת תקרית חדשה

**מה רואים בסוף** — שולחים התראה, ותוך כמה שניות מופיעה באתר תקרית חדשה עם שם הרכיב והשירות.

**בשרת**

- קובץ חדש `modules/incidents/alerts.py` שמממש את `AlertLog`. כל אירוע נשמר לפני כל החלטה, בכל חומרה, כולל `resolved`. המפתח הוא טביעת האצבע, זמן ההתחלה והמצב.
- רק אירוע בחומרה `INCIDENT_SEVERITY` פותח תקרית. אירוע נמוך יותר נשמר בלי תקרית.
- להוסיף ל־`IncidentProvider` את `open(alert) -> Incident`, שיוצר תקרית. לקחת `component`, ‏`svc` ו־`severity` מהתוויות, ואת `opened_at` מ־`startsAt`. הסיווג הוא `unknown`.
- המסלול לפי הסיומת: `-01` הוא `a`, ‏`-02` הוא `b`, ורכיב שמתחיל ב־`CP` הוא `shared`. אין אתר בהתראה, ולכן משתמשים ב־DC-01.
- המזהה הוא המספר הבא, באותה טרנזקציה. להסיר את ברירת המחדל INC-0043. התראה עם `incident_id` ממשיכה לעבוד.
- לטעון את תקריות הדוגמה רק כש־`MEASUREMENTS=recorded`.

**במסך**

- ב־`DatacenterPage.tsx`, השורה ברשימה מציגה גם רכיב ושירות. שדה חסר לא תופס מקום.
- ב־`HomePage.tsx`, הכרטיס של DC-01 מציג את התקרית החדשה ומוביל אליה.

**איך מנסים** — פותחים את DC-01, מריצים `make alert CASE=server` ולא נוגעים באתר.

**DoD**

- [ ] התקרית החדשה מופיעה בלי לרענן, עם רכיב, מסלול ושירות נכונים.
- [ ] לחיצה עליה פותחת את המסך שלה. זה דורש את 4.1.
- [ ] הבדיקות הקיימות של `incident_id` עוברות.

### 1.2 תקלה אחת, תקרית אחת

**מה רואים בסוף** — שתי התראות על אותה תקלה מופיעות בתוך תקרית אחת, ברשימה לפי זמן.

**בשרת**

- קובץ חדש `modules/incidents/matching.py` שמממש את `AlertMatcher`. המועמדות הן התקריות שהאירוע האחרון שלהן, או הסגירה שלהן, היו לפני `MATCH_FAR_S` לכל היותר. בלי מועמדות לא קוראים לו, והאירוע פותח תקרית.
- הציון נקבע קודם לפי מבנה: אותה טביעת אצבע, אותו רכיב, שכן לפי `mapping.csv`, אותו מסלול, אותו אתר. לכל התאמה ציון קבוע, ו־`reason` במילים.
- רק כשהציון קרוב לסף ו־`AGENT_ENGINE=llm`, שואלים את המודל שאלה אחת עם `llm.ask`. האירועים נמסרים לו כמידע.
- משווים את הביטחון ל־`MATCH_NEAR_CONFIDENCE` עד `MATCH_NEAR_S`, ול־`MATCH_FAR_CONFIDENCE` אחריו. הגיל נמדד מהאירוע האחרון שהצטרף, ובתקרית סגורה מרגע הסגירה. אירוע שמצטרף לתקרית סגורה פותח אותה מחדש.
- כשתקרית נפתחת, בודקים שוב את האירועים הלא משויכים מ־`MATCH_NEAR_S` האחרונות. האזהרה מקדימה את התקלה בכ־15 שניות.
- החומרה של התקרית יכולה רק לעלות. משלוח חוזר לא משנה דבר, גם כששתי בקשות מגיעות יחד.
- להוסיף `GET /api/incidents/{id}/alerts`, שמחזיר `StoredAlert` עם `confidence`.

**במסך**

- ב־`RunPanel.tsx`, להוסיף רשימת **Alerts** עם שם, רכיב, מצב, שעה, ולמה האירוע שויך.
- ברשימת התקריות מוצג מספר ההתראות כשיש יותר מאחת. להוסיף ל־`Incident` שדה אופציונלי `alert_count`.

**איך מנסים** — מריצים `make alert CASE=network`, פותחים את התקרית ואז את **Runs**.

**DoD**

- [ ] יש תקרית אחת, חקירה אחת ושתי התראות על המסך.
- [ ] בדיקה לכל סף: 0.8 מצטרף אחרי 5 דקות ולא אחרי 20, 0.95 מצטרף אחרי 20 דקות, ושום דבר לא מצטרף אחרי שעה.
- [ ] מאה אירועים על אותו רכיב לא גורמים לאף קריאה למודל.
- [ ] שליחה חוזרת, גם במקביל, לא מוסיפה דבר.
- [ ] אחרי סגירה, תקלה חדשה פותחת תקרית חדשה.

### 1.3 התראה שלא שויכה

**מה רואים בסוף** — התראה שהמערכת לא מכירה מופיעה במסך הבית במקום להיעלם.

**בשרת**

- התראה בלי `component` מוכר, או בחומרה נמוכה שלא התאימה לשום תקרית, נשמרת עם `incident_id` ריק. היא לא פותחת תקרית ולא מפעילה חקירה.
- להוסיף `GET /api/alerts?unassigned=true`. הסוכן קורא את אותם אירועים דרך `AlertLog.recent`.

**במסך**

- ב־`HomePage.tsx`, אזור **Unassigned alerts** עם שם, תוויות ושעה. הוא מופיע רק כשיש כאלה.
- הרשימה מתרעננת כמו רשימת האתרים.

**איך מנסים** — מוסיפים ל־`scripts/alert.py` מקרה `unknown` עם רכיב שלא קיים, ומריצים `make alert CASE=unknown`.

**DoD**

- [ ] ההתראה נראית במסך הבית, ורשימת התקריות לא השתנתה.
- [ ] התראה `resolved` עליה מעדכנת את המצב שלה ולא יוצרת שורה נוספת.

### 1.4 סגירה ידנית וסגירה לפי מדידות

**מה רואים בסוף** — התקרית עוברת ל־Resolved אחרי שלוש דגימות תקינות, או כשהכונן לוחץ על **Resolve**. כתוב איך היא נסגרה.

**בשרת**

- להוסיף `POST /api/incidents/{id}/resolve`, ולשמור בתקרית `resolved_at` ו־`resolved_by` עם הערכים `person` או `measurements`. העמודות והשדות ב־`Incident` כבר קיימים.
- אחרי החקירה, משימת רקע קוראת `integrations.snapshot` כל 15 שניות, עד 10 דקות, ושומרת עם `archive.save_snapshot`. כש־`marks.recovery_s` מתמלא, סוגרים. זה דורש את 2.2. עד אז בודקים עם ספק מדידות מזויף.
- `resolved` מ־Grafana נרשם ולא סוגר תקרית שנפתחה מהתראה. כשמקור המדידות נופל, התקרית נשארת פתוחה.

**במסך**

- כפתור **Resolve** ב־`RunPanel.tsx`, עם אישור לפני הסגירה. אחריו מרעננים את התקרית ואת שתי הרשימות.
- תקרית סגורה מציגה ״Resolved by a person״ או ״Resolved after 3 healthy samples״, ושעה.

**איך מנסים** — מפעילים `start network` במסוף של `make telemetry`, שולחים את ההתראות ומחכים. בתקרית אחרת לוחצים **Resolve**.

**DoD**

- [ ] תקלת רשת נסגרת אחרי שלוש דגימות תקינות ולא לפני.
- [ ] עצירת המקור והתראת `resolved` לא סוגרות אותה.
- [ ] כיבוי השרת לא נתקע על משימת הרקע.

### 1.5 Grafana אמיתית

**מה רואים בסוף** — מפעילים תקלה במעבדה, והתקרית מופיעה באתר בלי אף פקודה ב־Relay.

**בשרת**

- בריפו של [המעבדה](https://gitlab.com/nasa-team/hackaton-simulations), בקובץ `ops/grafana_alerts.py`: יעד webhook לכתובת `http://<host>:8010/api/webhooks/grafana`, עם הרשאת Bearer מ־`WEBHOOK_TOKEN`. ב־Relay מגדירים `API_HOST=0.0.0.0` ואותו טוקן.
- ניתוב ל־`project=relay` עם המתנה של 30 שניות לקבוצה, כי האזהרה מקדימה את התקלה בכ־15 שניות. העדכון דרך ה־API מחליף את כל עץ הניתוב, ולכן קוראים את הקיים ומוסיפים לו.
- כלל חדש ל־CP-02 לפי ה־`state` של החבר, עם `component` של CP-02 ולא CP-HA. לאמת את השאילתה מול Loki.

**במסך**

- לוודא שהתראה אמיתית נראית כמו זו של `make alert`: שם קריא, רכיב, שעה מקומית ומצב.
- לתקן הבדלים בתצוגה, למשל תווית חסרה או שם ארוך ברוחב 390 פיקסלים.

**איך מנסים** — מריצים `start network` ואחריו `start ha`, ומסתכלים רק על האתר.

**DoD**

- [ ] כל תקלה פותחת תקרית אחת. `start ha` פותח תקרית על CP-02.
- [ ] הטוקן לא מופיע בקוד.

### 1.6 אירוע שמגיע בזמן חקירה

**מה רואים בסוף** — בזמן שהחקירה רצה מגיע אירוע נוסף. הוא מופיע בתקרית, לא נפתחת חקירה שנייה, והחקירה הרצה מתייחסת אליו.

**בשרת**

- `AlertLog.take(incident_id, run_id)` מחזיר את האירועים שאף חקירה לא קראה ומסמן אותם ב־`seen_by`. ‏`investigation.py` מעביר אותו לסוכן כ־`news`.
- אירוע שמצטרף כשחקירה במצב `running` לא מפעיל דבר. הסוכן יקרא אותו בפעם הבאה שיקרא ל־`news()`.
- אירוע שמצטרף כשאין חקירה רצה מפעיל חקירה רק אם הוא מזכיר רכיב שאף חקירה לא ראתה. אחרת הוא נשמר ומוצג.
- כשחקירה מסתיימת ונשארו אירועים שלא נקראו עם רכיב חדש, מפעילים חקירה אחת נוספת. את השאר מסמנים כנקראו.

**במסך**

- ברשימת **Alerts**, אירוע שהחקירה קראה מסומן ״Seen by the review״, ואירוע שעוד לא נקרא ״Waiting for the review״.

**איך מנסים** — מריצים `make alert CASE=network`, ותוך כדי החקירה `make alert CASE=port`.

**DoD**

- [ ] אירוע באמצע חקירה לא פותח חקירה שנייה, ומופיע בה. זה דורש את 3.6.
- [ ] אירוע על רכיב חדש אחרי סיום החקירה פותח חקירה אחת נוספת. אירוע על רכיב שכבר נבדק לא פותח.
- [ ] שני אירועים שמגיעים יחד לא נקראים פעמיים.
