# סרטון Relay · 30 שניות

התקלה: הפורט `eth1-3` של חומת האש **CP-01** נפל, ואיתו הקישור לפורט `Eth1/7` של ליבת הרשת **SW-01**.
Relay מוכיח מהמדידות שהבעיה בג׳יביק (SFP) של CP-01: הוא משדר חלש ב־15 dB, והסיב וה־SFP של SW-01 תקינים. צוות ה־DC מחליף את הג׳יביק, ו־Relay מאמת את התיקון ושולח דוח.

כ־25 מתוך 30 השניות (4.4–28.8) מראות את Relay: את שמונת השלבים, את האימות, את הדוח ואת הערך. מהשלב השני כל שלב מתחיל יחד עם המשפט שלו בקריינות.

| קובץ | מה זה |
|---|---|
| `relay-animatic.mp4` | הסרטון המלא, ‏1920×1080, ‏30fps. לא נשמר ב־git: מפיקים אותו בפקודה למטה |
| `animatic.html` | המקור. פותחים בדפדפן והסרטון מתנגן בלולאה |
| `render.cjs` | מפיק את ה־MP4 עם הקריינות, תמונות בודדות ומסכים נקיים |
| `narration.mp3` | הקריינות, ‏18.6 שניות. `NARRATION` ב־`animatic.html` חותך אותה בהפסקות וקובע איפה כל משפט מתחיל |
| `inserts/` | מסך Grafana ומסך Relay לכל שלב, נקיים, להדבקה על מסכים בצילום |
| `fonts/` | הגופן Heebo לעברית (רישיון OFL) |

```bash
cd docs/video && node render.cjs
```

```bash
cd docs/video && node render.cjs --inserts
```

## לוח זמנים

| זמן | מה רואים | כתובית · קריינות |
|---|---|---|
| 0.0–1.6 | מעבר מהיר בין שורות הארונות, עד ארון C01 שעליו נורה אדומה | **התגלה פורט תקול ב־Firewall של הרשת** |
| 1.4–2.9 | בתוך הארון: חומת האש CP-01, והפורט `eth1-3` מהבהב באדום | **מה בדיוק גורם לבעיה? מה עושים?** |
| 2.7–4.7 | NOC: ‏Grafana מציג FIRING ‏Cisco port down, ושולח הודעה לתורן ה־NOC, לצוות הרשתות ול־Relay | **ה־Grafana של ה־NOC עלה על התקלה** / והודיע לגורמים הרלוונטיים |
| 4.4–6.2 | **שלב 1 · קבלת התראות:** חמש התראות נכנסות מ־Grafana. בכותרת מתחיל שעון "Time to root cause" | **Relay מקבל את ההתראות מ־Grafana** |
| 6.1–8.8 | **שלב 2 · Incident:** ארבע התראות מצטרפות ל־INC-0043 בביטחון 0.94. התראת ה־CPU של dellesx02 נשארת בצד | **מאחד את ההתראות לתקלה אחת** · קריינות מ־6.3 |
| 8.7–11.0 | **שלב 3 · מאגר ידע:** ‏INC-0031 (אותו סימפטום, ג׳יביק), ‏runbook ונוהל החלפת SFP | **מחפש תקלות דומות מהעבר** · קריינות מ־8.8 |
| 10.9–15.3 | **שלבים 4–5 · גישה וחקירה:** ה־Agent מתחבר ל־SW-01, ‏SW-02, ‏CP-01, ‏CP-02 ולטלמטריה בקריאה בלבד. CP-01 משדר −17.6 dBm וה־bias של הלייזר שלו מחוץ לטווח; SW-01 משדר תקין ו־CP-01 קולט אותו, כלומר הסיב תקין | **מתחבר לרכיבים ברשת ומתחיל לחקור** · קריינות מ־11.0, ושקט מ־13.6 בזמן החקירה |
| 15.3–17.0 | **הממצא:** ה־SFP ב־CP-01 בציון 0.93. השעון נעצר על 0:47, ונוחתת חותמת **"מקור התקלה נמצא תוך 47 שניות"** | **הבעיה היא בג׳יביק – המלצתי היא להחליף אותו** · "הבעיה היא בג'יביק" מ־15.3 |
| 17.0–18.7 | **שלב 6 · הצעת פתרון:** להחליף את ה־SFP ב־CP-01 eth1-3, מה לבדוק אחרי, ושליחת כרטיס עבודה לצוות DC | אותה כתובית · "המלצתי היא להחליף אותו" מ־17.0 |
| 18.7–22.8 | **שלב 7 · החלפת הג׳יביק:** הסיב יוצא, הג׳יביק הישן יוצא, חדש נכנס (NEW · SFP-10G-SR), הסיב חוזר והנורה עוברת מכתום לירוק. Relay מאמת קישור, Tx ו־CRC | **צוות מבצע את המלצת המערכת והתקלה נפתרה** · קריינות מ־18.9 |
| 22.4–24.9 | **שלב 8 · דוח:** סיבה מאושרת, השפעה וציר זמן. נפתר תוך 7 דקות, הסיבה נמצאה תוך 47 שניות | **מתקבל דוח סופי וניפגש בתקלה הבאה...** · קריינות מ־22.5 עד 25.4 |
| 24.3–28.8 | **הערך:** "כמה זמן לוקח להבין מה התקלה?" בלי Relay: 30 דקות עד כמה שעות. עם Relay: שניות עד כמה דקות. ואז **משעות לדקות** | **זמן התגובה לתקלה מתקצר** / פחות זמן השבתה · פחות לחץ בלילה · יותר זמינות |
| 28.4–30.0 | הלוגו של Relay | **מהתראה לפתרון. בדקות, לא בשעות.** |

בצד ימין יש פאנל קבוע עם השמונה שלבים, מ־4.4 עד 24.2. השלב הנוכחי מודגש, וכל שלב שהסתיים מסומן בווי.

סצנת הערך לא מבטיחה יחס קבוע: עם Relay זה שניות עד כמה דקות, לפי התקלה. 47 השניות בשעון ובחותמת הן של התרחיש בסרטון ולא נמדדו.

## גרסה מצולמת

כל החלק של Relay (4.4–24.9, חוץ מהתקריב של שלב 7) הוא מסך תוכנה. הוא נשאר כמו שהוא גם בגרסה הפוטוריאליסטית.
מחליפים רק את ארבעת השוטים הפיזיים: המעבר, הארון, ה־NOC והחלפת הג׳יביק.
מחוללי וידאו מעוותים טקסט על מסכים, ולכן ב־NOC מדביקים בעריכה את `inserts/grafana-noc.png` על מסך ריק.

סגנון משותף, מוסיפים לסוף כל פרומפט:

> Photorealistic, shot on ARRI Alexa 35, 35mm anamorphic lens, shallow depth of field, cold blue-white data center lighting, subtle haze, realistic reflections, natural film grain, 24fps, no text, no logos, no brand names.

**מעבר (3 שניות)**
> Fast forward dolly hyperlapse down a cold aisle between two long rows of black server racks in a modern data center at night. Perforated black rack doors with hundreds of tiny blinking green and blue status LEDs, raised-floor tiles, linear LED ceiling lights, yellow fiber trays overhead. One rack on the right, three quarters down the aisle, has a red beacon on top casting pulsing red light. The camera rushes forward, whips right and stops face-on to that rack, tilting up toward the beacon.

**ארון (3 שניות)**
> The camera pushes through an open perforated rack door into a 42U rack: fiber patch panel with aqua LC cables, a 1U core switch with 48 SFP+ ports, a brush cable manager, a 2U light-grey firewall appliance with a magenta top stripe and an expansion card with four SFP+ ports, then servers and a storage shelf. Rack focus onto the firewall: an aqua duplex LC fiber is plugged into its third SFP+ port, and the LED next to it blinks red while the others are steady green. Macro detail.

**NOC (4 שניות)**
> A dark network operations center at night. Two operators seen from behind, silhouetted, at a curved desk facing a video wall. The large center monitor flashes a red critical alert on a dark dashboard; the side monitors show calm blue and green charts. Slow push-in toward the center monitor; one operator picks up a phone. The center screen is a clean bright rectangle, ready for screen replacement.

**החלפת הג׳יביק (4 שניות)**
> Extreme close-up macro of gloved technician hands at the faceplate of a light-grey firewall appliance in a server rack. The hand unplugs an aqua duplex LC fiber connector, pulls the silver bale of an SFP+ transceiver whose LED blinks red and slides the module out, inserts a brand-new SFP+ module, and plugs the fiber back in. The port LED blinks amber, then turns steady green. Cold rack lighting, a headlamp beam crosses the frame.

אם השוט עם הידיים לא יוצא טוב, 4 שניות בטלפון של החלפת ג׳יביק אמיתית בכל מתג ייראו טוב יותר.

## סאונד

- קריינות: `narration.mp3`, כבר בתוך ה־MP4. כדי להחליף אותה, שומרים קובץ חדש באותו שם ומעדכנים את נקודות החיתוך ב־`NARRATION`. אם משפט מתארך, מזיזים גם את `KNOTS` כדי שהשלב יחכה לו.
- מוזיקה (עוד לא בסרטון): פולס אלקטרוני נמוך מתחת לקריינות. ב־15.3, כשהג׳יביק מזוהה, הוא נעצר לרגע, ואקורד נפתח כשהנורה הופכת לירוקה (21.8).
- אפקטים (עוד לא בסרטון): ביפ אזעקה בארון, ‏whoosh בכל מעבר, "טיק" לכל התראה ולכל וי בפאנל השלבים, קליק של מחבר LC ב־21.3.

## מה במסכים נבדה לסרטון

מהסימולציה מגיעים שמות הרכיבים, ההתראות (`Cisco port down`, ‏`Cisco rising CRC errors`, ‏`HA state change`, ‏`Port down`, ‏`CPU > 90%`) והתוויות `port`, ‏`peer` ו־`peer_port`. גם כללי השיוך, 0.7 עד 10 דקות, וגישת הקריאה בלבד באים מ־`AGENTS.md`.
כל השאר נבדה לסרטון: ערכי Tx ו־Rx, הציונים, ‏INC-0031, מספר המסמכים, ‏47 השניות ו־7 הדקות. המסכים הם שחזור במראה המוצר, לא צילומי מסך של האתר.
