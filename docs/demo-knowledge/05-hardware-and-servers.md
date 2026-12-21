# Dell ו־Cisco · שרתים, חומרה וסביבה

## ספק כוח בשרת Dell · PSU

בהתראת Hardware component down על dellesx01 בודקים ב־`dell_server_read_hardware` את מצב psu1. ב־`dell_server_read_changes` מאתרים מעבר מ־OK ל־Critical וב־`dell_server_read_system` בודקים PowerState. אם השרת עדיין דולק, מתעדים את כשל הספק ואת זמינות השירות בנפרד. מצב ספק חלופי דורש מדידה משלו.

## כשל בזיכרון שרת Cisco · DIMM-A1

עבור SRV-01 המכונה גם ciscowin01, משווים את החריץ DIMM-A1 ב־`cisco_server_read_hardware` לרשומת dimm ב־`cisco_server_read_changes`. מצב Critical של חריץ מצביע על תקלה ברכיב. התראת ניצול זיכרון גבוה מתארת עומס ודורשת בדיקה אחרת. בהעברה לצוות השרתים מציינים את שם השרת, החריץ וזמן שינוי המצב.

## שרת לא זמין · Device down

ב־`cisco_server_read_system` או `dell_server_read_system` בודקים אם נמדד PowerState מסוג Off. כשהשרת כבוי, רכיבים עשויים להפסיק לדווח. ערכים חסרים אינם עדות לכשל בו־זמני בכל הרכיבים. השוואה בין זמן הכיבוי, ירידת קישורי הרשת ומצב המתג עוזרת לזהות מה אירע קודם.

## עומס משאבים · CPU usage above 90% ו־High memory usage

במעבדה סף המעבד הוא מעל 90% וסף הזיכרון הוא 90% ומעלה. בשרתים משווים דגימות CPU באמצעות `dell_server_read_cpu_usage` או `cisco_server_read_cpu_usage`. במתגים בודקים `switch_resources`. חשוב לזהות את הרכיב שנמדד ולהשוות את משך העומס לזמן הפגיעה בשירות.

## קירור והזנה במתג · High inlet temperature

ב־SW-01 בודקים את `switch_environment` מול התראות fan1 ו־psu1. סף טמפרטורת הכניסה במעבדה הוא 45 מעלות צלזיוס ומעלה. אם הטמפרטורה עלתה אחרי כשל מאוורר, מתעדים את סדר האירועים ומעבירים לצוות התשתיות. לפני דיווח על חזרה לשגרה בודקים טמפרטורה, מאווררים והזנה בנפרד.
