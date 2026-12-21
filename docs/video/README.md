# סרטון Relay · 30 שניות

התקלה: SFP (ג'יביק) תקול בפורט `eth1-3` של חומת האש **CP-01**, שמחובר לפורט `Eth1/7` של ליבת הרשת **SW-01**.
הסיפור: חדר השרתים ← NOC ב־Grafana ← צוות רשתות ב־Relay ← צוות DC מחליף את ה־SFP.

| קובץ | מה זה |
|---|---|
| `relay-animatic.mp4` | הסרטון המלא, ‏1920×1080, ‏30fps. אנימטיק מוכן להצגה, וגם שבלונת תזמון לגרסה המצולמת. לא נשמר ב־git: מפיקים אותו בפקודה למטה |
| `animatic.html` | המקור. פותחים בדפדפן והסרטון מתנגן בלולאה |
| `render.cjs` | מפיק את ה־MP4, תמונות בודדות ומסכים נקיים |
| `inserts/` | מסכי Grafana ו־Relay נקיים, להדבקה על מסכים בצילום אמיתי או מג'ונרט |
| `fonts/` | הגופן Heebo לעברית (רישיון OFL) |

```bash
cd docs/video && node render.cjs
```

```bash
cd docs/video && node render.cjs --inserts
```

## למה יש כאן שתי גרסאות

את האנימטיק בנינו כאן, והוא מסונכרן עם התוכן האמיתי: שמות הרכיבים, ההתראות שהסימולציה שולחת ומראה המוצר. סרטון "ריאליסטי לחלוטין", כלומר פוטוריאליסטי, אי אפשר לרנדר כאן. צריך לג'נרט אותו במחולל וידאו (Veo 3, ‏Sora 2, ‏Kling 2.x או Runway Gen-4), או לצלם בחדר שרתים אמיתי. בשביל זה יש למטה פרומפט לכל שוט.

**כלל אחד חשוב:** מחוללי וידאו מעוותים טקסט על מסכים. בשוטים 2 ו־3 מבקשים מסך ריק וזוהר, ומדביקים עליו בעריכה את `inserts/grafana-noc.png` ואת `inserts/relay-report.png` (After Effects, ‏DaVinci Resolve או CapCut, במעקב ארבע פינות). כך הטקסט חד ונכון.

## לוח זמנים

| זמן | סצנה | מה רואים | כיתוב |
|---|---|---|---|
| 0.0–3.8 | 1א · מעבר בין שורות | תנועה מהירה קדימה במעבר הקר בין שתי שורות ארונות. בסוף המעבר המצלמה פונה ימינה לארון C01, שעליו מהבהבת נורה אדומה | **DC-01 · חדר השרתים · 02:14** / נורה אדומה בשורה C |
| 3.4–7.0 | 1ב · בתוך הארון | נכנסים דרך הדלת. רואים מתג ליבה, מארגן כבלים, חומת אש, שרתים ו־NetApp. הפוקוס עובר לחומת האש CP-01, והנורה של `eth1-3` מהבהבת באדום | **SFP תקול בפורט eth1-3** / הקישור לליבת הרשת SW-01 נפל |
| 6.6–13.2 | 2 · NOC | חדר מוחשך עם קיר מסכים. במסך המרכזי Grafana מציג FIRING ‏Cisco port down, ומתחת: הקישור בין SW-01 ל־CP-01 נפל, והאשכול רץ בלי גיבוי. גרף CRC שמזנק, מצב קישור ‏DOWN, ‏1/2 נתיבים | **התראה קריטית: Cisco port down** |
| 12.8–23.4 | 3 · צוות רשתות | מסך Relay: ההתראה נכנסת, הקישור באדום על המפה ו־Atlas בודק חמישה דברים. אחר כך נפתח דוח: מה נשבר, איפה, מה המשמעות ואיך מתקנים, עם המדידות | **Relay קולט את ההתראה וחוקר לבד** ← **דוח מדויק תוך פחות מדקה** |
| 23.0–28.2 | 4 · צוות DC | תקריב על הפורט: מנתקים את הסיב, שולפים את ה־SFP ומכניסים חדש. הנורה עוברת לכתום ואז לירוק, ‏Grafana מציג RESOLVED ו־Relay סוגר את התקרית | **מחליפים את ה־SFP בדיוק בפורט שבדוח** ← **הקישור חזר. התקלה טופלה.** |
| 27.8–30.0 | סיום | הלוגו של Relay | **מהתראה לפתרון. בפחות מדקה.** |

**המעברים** הם דחיפה מהירה קדימה: השוט היוצא מאיץ לתוך המצלמה ומיטשטש, הבא מגיע ממרחק, ובאמצע יש הבזק קצר ופסי מהירות. בעריכה של חומר מצולם: הדחיפה מגיעה עד 8 פריימים לפני החיתוך, ‏speed ramp ל־300%, ‏zoom blur, ‏whoosh.

## פרומפטים לגרסה הפוטוריאליסטית

מומלץ לג'נרט קודם תמונת פתיחה לכל שוט (Midjourney, ‏Flux או Imagen), ואחר כך image-to-video. כך הארון, הציוד והתאורה נשארים זהים בין השוטים. לשוטים 1א→1ב ו־4: הפריים האחרון של שוט אחד הוא הפריים הראשון של הבא.

סגנון משותף, מוסיפים לסוף כל פרומפט:

> Photorealistic, shot on ARRI Alexa 35, 35mm anamorphic lens, shallow depth of field, cold blue-white data center lighting, subtle haze, realistic reflections, natural film grain, 24fps, no text, no logos, no brand names.

**שוט 1א · מעבר בין שורות (4 שניות)**
> Fast forward dolly hyperlapse down a cold aisle between two long rows of black server racks in a modern data center at night. Perforated black rack doors with hundreds of tiny blinking green and blue status LEDs, raised-floor perforated tiles, linear LED ceiling lights, yellow fiber cable trays overhead. One rack on the right, three quarters down the aisle, has a red rotating beacon on top casting pulsing red light on the floor and ceiling. The camera rushes forward, then whips right and stops face-on to the rack with the red beacon, tilting up slightly toward the beacon.

**שוט 1ב · בתוך הארון (4 שניות)**
> The camera pushes through an open perforated rack door into a 42U rack. Top to bottom: fiber patch panel with aqua LC cables, a 1U core switch with 48 SFP+ ports and green link lights, a brush cable manager, a 2U light-grey firewall appliance with a magenta top stripe, a small LCD and an expansion card with four SFP+ ports, then 2U servers and a storage shelf. Rack focus onto the firewall: on its third SFP+ port an aqua duplex LC fiber is plugged into a silver transceiver, and the port LED next to it blinks red. The other port LEDs are steady green. Macro detail, the red LED reflects on the metal faceplate.

**שוט 2 · NOC (6 שניות)**
> A dark network operations center at night. Two operators seen from behind, silhouetted, at a curved desk facing a video wall of six monitors. The large center monitor flashes a red critical alert banner on a dark dashboard; the side monitors show calm blue and green line charts and a grid of green status tiles with one magenta tile. Slow push-in toward the center monitor, one operator leans forward. The center screen is a clean bright rectangle, ready for screen replacement.

הדבקה: `inserts/grafana-noc.png` על המסך המרכזי.

**שוט 3 · צוות רשתות (10 שניות)**
> A network engineer at a desk in a dim open-plan office at night, city bokeh through the window behind. Over-the-shoulder shot of a large monitor showing a white web application with a network topology map and a side panel. The engineer leans in, reads, nods, and points at the screen. Slow push-in until the monitor fills the frame. The monitor shows a clean white screen, ready for screen replacement.

הדבקה: `inserts/relay-investigating.png` ב־12.8–17.3, ו־`inserts/relay-report.png` מ־17.3. המסך המלא באנימטיק (`relay-animatic.mp4`, ‏17.3–23.4) יכול להחליף את סוף השוט, כדי שהדוח יהיה קריא.

**שוט 4 · צוות DC (5 שניות)**
> Extreme close-up macro of gloved technician hands at the faceplate of a light-grey firewall appliance in a server rack. The hand unplugs an aqua duplex LC fiber connector, flips the bale latch and pulls out a silver SFP+ transceiver whose port LED is blinking red, inserts a new transceiver, then reconnects the fiber. The port LED blinks amber, then turns steady green. Cold rack lighting, shallow depth of field, a headlamp beam crosses the frame.

**סיום (2 שניות):** לוקחים מהאנימטיק את 27.8–30.0 כמו שהוא.

## סאונד

- מוזיקה: פולס אלקטרוני נמוך, 120BPM, שבונה מתח עד שהדוח נפתח (17.3) ונפתח לאקורד מז'ורי כשהנורה הופכת לירוקה (26.9).
- אפקטים: זמזום מאווררים וביפ של אזעקה בסצנה 1, ‏whoosh בכל מעבר, צליל התראה של Grafana ב־7.5, הקלקות מקלדת ו"טיק" לכל בדיקה של Atlas, קליק של SFP שנכנס ב־25.6.
- קריינות (אם רוצים): "02:14. ג'יביק אחד נשרף, וחומת האש איבדה את הדרך לליבה. ב־NOC רואים התראה. Relay כבר יודע מה נשבר, איפה, ומה עושים. צוות ה־DC מחליף, והכול חוזר. Relay. מהתראה לפתרון, בפחות מדקה."

## מה במסכים נבדה לסרטון

שמות הרכיבים, ההתראות `Cisco port down`, ‏`Cisco rising CRC errors` ו־`HA state change` והתוויות `port`, ‏`peer` ו־`peer_port` מגיעים מהסימולציה. המספרים בדוח הם דוגמה ולא מדידה: CRC 4,812 לדקה, ‏Rx ‏−17.9 dBm, ‏41 שניות, ‏INC-0031. גם המסך של Relay הוא שחזור במראה המוצר, ולא צילום מסך של האתר. אם רוצים שהמסך יהיה המוצר עצמו, מריצים את תרחיש ה־port (`make alert CASE=port`) ומצלמים את הדוח שנוצר.
