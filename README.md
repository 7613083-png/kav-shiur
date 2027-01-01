# kav-shiur
## הקריין האוטומטי

טקסט חדש שנכתב באתר (הודעה כתובה, מבזק, פתיח, שם חדש באלפון) מוקלט בקול הקריין על ידי `worker/render.py`, שרץ ב-GitHub Actions בערך פעם בשעה (GitHub מדלג על חלק מההרצות). להפעלה מיידית: Actions ← narrator ← Run workflow. להפעלה: Settings ← Secrets and variables ← Actions ← New repository secret, בשם `YEMOT_TOKEN` ובערך `מספר-הקו:סיסמה`. בלי הסוד המשימה אינה עושה דבר, והטקסט מוקרא בקול ממוחשב.

הקריינות: BlueTTS (רישיון MIT), קולות על בסיס LibriTTS-R (רישיון CC BY 4.0).
