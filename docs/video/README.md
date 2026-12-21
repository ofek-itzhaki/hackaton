# סרטון Relay · 30 שניות

התקלה: הפורט `eth1-3` של חומת האש **CP-01** נפל, ואיתו הקישור לפורט `Eth1/7` של ליבת הרשת **SW-01**.
Relay מוכיח מהמדידות שהבעיה בסיב ולא ב־SFP. צוות ה־DC מחליף את הסיב, ו־Relay מאמת את התיקון ושולח דוח.

כ־23 מתוך 30 השניות (5.0–28.6) מראות את Relay: את שמונת השלבים של החקירה, את האימות, את הדוח ואת הערך. הפתיחה מהירה, וכל שלב של Relay מואט באמצע כדי שאפשר יהיה לקרוא אותו.

| קובץ | מה זה |
|---|---|
| `relay-animatic.mp4` | הסרטון המלא, ‏1920×1080, ‏30fps. לא נשמר ב־git: מפיקים אותו בפקודה למטה |
| `animatic.html` | המקור. פותחים בדפדפן והסרטון מתנגן בלולאה |
| `render.cjs` | מפיק את ה־MP4, תמונות בודדות ומסכים נקיים |
| `inserts/` | מסך Grafana ומסך Relay לכל שלב, נקיים, להדבקה על מסכים בצילום |
| `fonts/` | הגופן Heebo לעברית (רישיון OFL) |

```bash
cd docs/video && node render.cjs
```

```bash
cd docs/video && node render.cjs --inserts
```

## לוח זמנים

| זמן | מה רואים | טקסט על המסך |
|---|---|---|
| 0.0–1.8 | מעבר מהיר בין שורות הארונות, עד ארון C01 שעליו נורה אדומה | **התגלה פורט תקול ב־Firewall של הרשת** |
| 1.6–3.3 | בתוך הארון: חומת האש CP-01, והפורט `eth1-3` מהבהב באדום | **מה בדיוק גורם לבעיה? מה עושים?** |
| 3.0–5.5 | NOC: ‏Grafana מציג FIRING ‏Cisco port down, ושולח הודעה לתורן ה־NOC, לצוות הרשתות ול־Relay | **ה־Grafana של ה־NOC עלה על התקלה** / והודיע לגורמים הרלוונטיים |
| 5.0–7.8 | **שלב 1 · קבלת התראות:** חמש התראות נכנסות מ־Grafana, וכל אחת נשמרת. בכותרת של Relay מתחיל שעון "Time to root cause" | שלב 1: **Relay מקבל את ההתראות מ־Grafana** |
| 7.7–10.3 | **שלב 2 · Incident:** ארבע התראות מצטרפות ל־INC-0043 בביטחון 0.94. התראת ה־CPU של dellesx02 לא מתאימה ונשארת בצד | שלב 2: **מאחד את ההתראות של התקלה לאירוע אחד** |
| 10.2–12.8 | **שלב 3 · מאגר ידע:** חיפוש בתקלות עבר ובנהלים. INC-0031, ‏runbook, נוהל החלפה ו־datasheet | שלב 3: **מחפש תקלות דומות מהעבר ונהלים** |
| 12.7–15.1 | **שלב 4 · גישה לרכיבי ניהול:** ה־Agent מתחבר ל־SW-01, ‏SW-02, ‏CP-01, ‏CP-02 ולטלמטריה, בקריאה בלבד | שלב 4: **מתחבר לרכיבי הרשת, לקריאה בלבד** |
| 15.0–18.5 | **שלב 5 · חקירה:** שני הצדדים משדרים תקין וקולטים חלש, וה־SFP תקין בשניהם. הסיב 0.91. השעון נעצר על 0:47, ובאמצע המסך נוחתת חותמת **"מקור התקלה נמצא תוך 47 שניות"** | שלב 5: **חוקר את כל הנתיב: הבעיה בסיב, לא בציוד** |
| 18.3–20.6 | **שלב 6 · הצעת פתרון:** להחליף את הסיב, מה לבדוק אחרי ההחלפה, ושליחת כרטיס עבודה לצוות DC | שלב 6: **ממליץ להחליף את הסיב** |
| 20.2–22.9 | **שלב 7 · החלפת הסיב:** הסיב הישן יוצא, החדש נכנס, והנורה עוברת מכתום לירוק. Relay מאמת קישור, Rx ו־CRC | שלב 7: **צוות DC מחליף את הסיב, Relay מאמת** |
| 22.6–24.9 | **שלב 8 · דוח:** סיבה מאושרת, השפעה וציר זמן. נפתר תוך 7 דקות, הסיבה נמצאה תוך 47 שניות. נשלח ל־NOC, לרשתות ול־DC | שלב 8: **Relay שולח דוח מלא לכל הצוותים** |
| 24.6–28.6 | **הערך:** "כמה זמן לוקח להבין מה התקלה?" פס אדום ארוך: בלי Relay, 30 דקות עד כמה שעות. פס ירוק קצר: עם Relay, שניות עד כמה דקות. ואז **משעות לדקות** | **זמן התגובה לתקלה מתקצר** / פחות זמן השבתה · פחות לחץ בלילה · יותר זמינות |
| 28.3–30.0 | הלוגו של Relay | **מהתראה לפתרון. בדקות, לא בשעות.** |

בצד ימין יש פאנל קבוע עם השמונה שלבים, מ־5.1 עד 24.7. השלב הנוכחי מודגש, וכל שלב שהסתיים מסומן בווי.

סצנת הערך לא מבטיחה יחס קבוע: עם Relay זה שניות עד כמה דקות, לפי התקלה. 47 השניות בשעון ובחותמת הן של התרחיש בסרטון ולא נמדדו.

## גרסה מצולמת

כל החלק של Relay (5.0–24.9, חוץ מהתקריב של שלב 7) הוא מסך תוכנה. הוא נשאר כמו שהוא גם בגרסה הפוטוריאליסטית.
מחליפים רק את ארבעת השוטים הפיזיים: המעבר, הארון, ה־NOC והחלפת הסיב.
מחוללי וידאו מעוותים טקסט על מסכים, ולכן ב־NOC מדביקים בעריכה את `inserts/grafana-noc.png` על מסך ריק.

סגנון משותף, מוסיפים לסוף כל פרומפט:

> Photorealistic, shot on ARRI Alexa 35, 35mm anamorphic lens, shallow depth of field, cold blue-white data center lighting, subtle haze, realistic reflections, natural film grain, 24fps, no text, no logos, no brand names.

**מעבר (3 שניות)**
> Fast forward dolly hyperlapse down a cold aisle between two long rows of black server racks in a modern data center at night. Perforated black rack doors with hundreds of tiny blinking green and blue status LEDs, raised-floor tiles, linear LED ceiling lights, yellow fiber trays overhead. One rack on the right, three quarters down the aisle, has a red beacon on top casting pulsing red light. The camera rushes forward, whips right and stops face-on to that rack, tilting up toward the beacon.

**ארון (3 שניות)**
> The camera pushes through an open perforated rack door into a 42U rack: fiber patch panel with aqua LC cables, a 1U core switch with 48 SFP+ ports, a brush cable manager, a 2U light-grey firewall appliance with a magenta top stripe and an expansion card with four SFP+ ports, then servers and a storage shelf. Rack focus onto the firewall: an aqua duplex LC fiber is plugged into its third SFP+ port, and the LED next to it blinks red while the others are steady green. Macro detail.

**NOC (4 שניות)**
> A dark network operations center at night. Two operators seen from behind, silhouetted, at a curved desk facing a video wall. The large center monitor flashes a red critical alert on a dark dashboard; the side monitors show calm blue and green charts. Slow push-in toward the center monitor; one operator picks up a phone. The center screen is a clean bright rectangle, ready for screen replacement.

**החלפת הסיב (4 שניות)**
> Extreme close-up macro of gloved technician hands at the faceplate of a light-grey firewall appliance in a server rack. The hand squeezes the latch of an aqua duplex LC fiber connector, unplugs it from a silver SFP+ transceiver whose LED blinks red, and plugs in a brand-new aqua patch cord with a yellow label. The port LED blinks amber, then turns steady green. Cold rack lighting, a headlamp beam crosses the frame.

אם השוט עם הידיים לא יוצא טוב, 4 שניות בטלפון של החלפת סיב אמיתית בכל מתג ייראו טוב יותר.

## סאונד

- מוזיקה: פולס אלקטרוני נמוך שמאיץ לאורך שלבי החקירה. ב־19.0, כשהסיב מזוהה, הוא נעצר לרגע, ואקורד נפתח כשהנורה הופכת לירוקה (23.9).
- אפקטים: ביפ אזעקה בארון, ‏whoosh בכל מעבר, צליל התראה ב־6.2, "טיק" לכל התראה ולכל וי בפאנל השלבים, קליק של מחבר LC ב־23.3.

## מה במסכים נבדה לסרטון

מהסימולציה מגיעים שמות הרכיבים, ההתראות (`Cisco port down`, ‏`Cisco rising CRC errors`, ‏`HA state change`, ‏`Port down`, ‏`CPU > 90%`) והתוויות `port`, ‏`peer` ו־`peer_port`. גם כללי השיוך, 0.7 עד 10 דקות, וגישת הקריאה בלבד באים מ־`AGENTS.md`.
כל השאר נבדה לסרטון: ערכי Tx ו־Rx, הציונים, ‏INC-0031, מספר המסמכים, ‏18 הדקות ופנל P-C01-07. המסכים הם שחזור במראה המוצר, לא צילומי מסך של האתר.
