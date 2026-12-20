# 05 | התראות ותקריות

**התוצר** — התראה אמיתית פותחת תקרית אחת וחקירה אחת, והתקרית נסגרת רק כשהמדידות חזרו לתקינות.

[לוח הצוות](README.md) · הנחיות לסוכן הקוד: [תקריות](../../backend/app/modules/incidents/AGENTS.md)

## במילים פשוטות

את/ה דלת הכניסה. קורית תקלה, ואף אחד לא לוחץ על כלום. המערכת מבינה שמשהו קרה, פותחת תיק אחד ומתחילה לבדוק.

תקלה אחת גורמת לכמה אזעקות. הכונן צריך לראות אירוע אחד עם כל האזעקות בתוכו, לא ערימה. ובסוף, שקט באזעקה לא אומר שהבעיה נפתרה. סוגרים רק כשהמדידות חזרו להיות תקינות.

**נראה טוב כאשר**

- תקלה אחת היא שורה אחת ברשימה.
- התראה לא מוכרת נשמרת ונראית, ולא נעלמת.
- אפשר לחזור מחר ולקרוא מה קרה, גם אחרי שהמדידות נמחקו.

**לא מתקבל**

- שתי חקירות על אותה תקלה.
- תקרית שנסגרה כי הניטור הפסיק לעבוד.
- התראה שנדבקה לתקרית לא קשורה.

## פרומפט להתחלה

מדביקים בשיחה חדשה של סוכן הקוד, מתוך תיקיית הפרויקט. הוא באנגלית כמו הקוד. אפשר להמשיך איתו בעברית.

```text
I am building "alerts and incidents" in Relay. You write the code, and I review it and try it in the product.

Read these first:
- AGENTS.md
- backend/app/modules/incidents/AGENTS.md
- docs/tasks/05-alerts.md (what to build, the technical detail and the definition of done)
- backend/app/modules/incidents/router.py, service.py, models.py and scripts/alert.py

The result we want:
A fault happens and nobody touches the product. Relay opens one incident, starts one investigation and keeps the history. Several alerts about the same fault stay together, and a repeated alert changes nothing.

Keep in mind:
- Real alerts have no incident_id. Today they all land on INC-0043, which is wrong.
- The demo and the browser tests send incident_id. That path must keep working.
- A "resolved" alert is not proof of recovery. Only healthy measurements are.
- Changing IncidentProvider affects others. Tell me what you want to add before you add it.

How we work:
1. Start with task 5.1 only. Read the code it touches, then tell me in plain Hebrew, in up to five lines, what you will change and how I will see that it works. Wait for my OK.
2. Write one failing test for the main behaviour, then the smallest change that makes it pass. Follow the patterns already in the code.
3. If the task page and the code disagree, or a decision is missing, stop and ask. Do not guess.
4. Run `make check`. Then go over the definition of done line by line, and say what you checked and what you could not check.
5. Give me the exact steps to try it myself. Do not commit and do not start the next task until I say so.
```

## משימות ופירוט טכני

**מה כבר עובד** — קליטת התראות עם אימות, מניעת כפילות, יומן אירועים, עדכון חי ושמירת דוחות. `make alert` שולח את אותן התראות ש־Grafana שולחת. תקרית חדשה נחקרת גם בלי מדידות חיות: לפי הרכיב בהתראה נבחרת הקלטה מתאימה.

**אם הזמן קצר** — מדגימים עם `make alert` במקום Grafana, והתקרית נשארת פתוחה בסוף הדמו.

### 5.1 פתיחת תקרית מהתראה

- להוסיף ל־`IncidentProvider` את `open(alert) -> Incident`. הוא מחזיר תקרית פתוחה מתאימה, או יוצר חדשה.
- לקחת `component`, ‏`svc` ו־`severity` מהתוויות. ‏`scenario="unknown"`, ‏`opened_at` הוא `startsAt`, והכותרת נבנית מ־`alertname` ומהרכיב.
- המסלול לפי הסיומת: `-01` הוא `a`, ‏`-02` הוא `b`, ורכיב שמתחיל ב־`CP` הוא `shared`. ההתראות לא כוללות אתר, ולכן משתמשים ב־DC-01.
- מזהה חדש הוא המספר הבא אחרי הגבוה ביותר, באותה טרנזקציה. התראה עם `incident_id` ממשיכה לעבוד כמו היום.
- לטעון את שלוש תקריות הדוגמה רק כש־`MEASUREMENTS=recorded`.

**DoD**

- [ ] `make alert CASE=server` פותח תקרית חדשה עם רכיב, מסלול ושירות נכונים.
- [ ] אין יותר ברירת מחדל INC-0043 בקוד.
- [ ] הבדיקות הקיימות של `incident_id` עוברות.

### 5.2 תקלה אחת, תקרית אחת

- המפתח לאיחוד הוא אתר ומסלול. התראה נוספת מצטרפת לתקרית הפתוחה, והחומרה יכולה רק לעלות.
- קבוצת התראות שהגיעה יחד מפעילה חקירה אחת. התראה שמצטרפת בזמן חקירה לא פותחת נוספת.
- המפתח למניעת כפילות נשאר תקרית, `fingerprint` ו־`startsAt`. לבדוק שתי בקשות שמגיעות באותו זמן.
- ב־Grafana האזהרה מקדימה את התקלה בכ־15 שניות. המתנה של 30 שניות לפני שליחת קבוצה מביאה את שתיהן יחד. ראו 5.5.

**DoD**

- [ ] `make alert CASE=network` פותח תקרית אחת וחקירה אחת.
- [ ] שליחה חוזרת, גם במקביל, לא מוסיפה דבר.
- [ ] תקלה חדשה אחרי סגירה פותחת תקרית חדשה.

### 5.3 שמירת כל התראה

- לכתוב לטבלת `alerts` כל התראה שהתקבלה, כולל `resolved`. ‏`incident_id` ריק כשאין התאמה.
- להוסיף `GET /api/incidents/{id}/alerts` ולהציג ב־`RunPanel.tsx` את רשימת ההתראות עם הזמן.
- התראה בלי `component` מוכר לא פותחת תקרית. להציג אותה במסך האתר כהתראה שלא שויכה.

**DoD**

- [ ] אחרי תקלת רשת רואים בתקרית את שתי ההתראות.
- [ ] התראה לא מוכרת מוצגת, ולא מפעילה חקירה.

### 5.4 סגירה לפי מדידות

- אחרי החקירה, משימת רקע קוראת `integrations.snapshot` כל 15 שניות, עד 10 דקות, ושומרת עם `archive.save_snapshot` לאותה הרצה.
- כש־`marks.recovery_s` מתמלא, קוראים ל־`resolve`. זה דורש את 4.4, ועד אז בודקים עם ספק מדידות מזויף.
- `resolved` מ־Grafana נרשם ולא סוגר תקרית שנפתחה מהתראה. כשמקור המדידות נופל, התקרית נשארת פתוחה.
- להוסיף `POST /api/incidents/{id}/resolve` וכפתור, לסגירה ידנית. אחרי אתחול המעקב לא מתחדש, ולכן צריך אותו.

**DoD**

- [ ] תקלת רשת נסגרת אחרי שלוש דגימות תקינות ולא לפני.
- [ ] עצירת המקור והתראת `resolved` לא סוגרות את התקרית.
- [ ] כיבוי השרת לא נתקע על משימת הרקע.

### 5.5 חיבור Grafana

- בריפו של [המעבדה](https://gitlab.com/nasa-team/hackaton-simulations), בקובץ `ops/grafana_alerts.py`.
- יעד מסוג webhook לכתובת `http://<host>:8010/api/webhooks/grafana`, עם הרשאת Bearer מהמשתנה `WEBHOOK_TOKEN`. ב־Relay מגדירים `API_HOST=0.0.0.0` ואותו טוקן.
- ניתוב ל־`project=relay` עם המתנה של 30 שניות לקבוצה. עדכון דרך ה־API מחליף את כל עץ הניתוב, ולכן קוראים את הקיים ומוסיפים לו.
- כלל חדש ל־CP-02: ‏`source` הוא `checkpoint`, ובודקים את `state` של החבר. התווית `component` צריכה להיות CP-02 ולא CP-HA. לאמת את השאילתה מול הלוגים ב־Loki.

**DoD**

- [ ] `start network` במסוף של המעבדה פותח תקרית ב־Relay בלי פעולה נוספת.
- [ ] `start ha` פותח תקרית על CP-02.
- [ ] הטוקן לא מופיע בקוד.

### 5.6 בדיקות למחזור החיים

- להרחיב את `test_incidents.py`: פתיחה, איחוד, כפילות, התראה לא מוכרת, `resolved`, התאוששות ואתחול.
- להשתמש ב־`cfg` וב־`create_app` כמו בבדיקות הקיימות, ובהתראות מ־`scripts/alert.py`, כדי שהבדיקה וההדגמה ישלחו את אותו דבר.

**DoD**

- [ ] כל שורה בסעיף ״לא מתקבל״ שלמעלה מכוסה בבדיקה.
- [ ] הבדיקות רצות בלי רשת ובלי המתנות ארוכות.
