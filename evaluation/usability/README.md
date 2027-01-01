# Usability sessions with the System Usability Scale (DIP-75)

Status: **prepared, the study is not complete.** Eight walkthroughs of the live site are in [`records/walkthroughs.csv`](records/walkthroughs.csv), with the reported results by task in [`records/walkthrough-tasks.csv`](records/walkthrough-tasks.csv); they are not counted as sessions. The answers in [`records/sus-reported.csv`](records/sus-reported.csv) give only a preliminary score (see [docs/evaluation.md](../../docs/evaluation.md), section 9.8). This page is all a moderator needs. Text that participants hear or read is in Russian.

- Goal: a mean SUS score of at least 70 (M5 in [evaluation/README.md](../README.md)), from at least 8 volunteers who are not team members.
- Records: [`records/sessions.csv`](records/sessions.csv) (one row per participant, with the questionnaire) and [`records/tasks.csv`](records/tasks.csv) (five rows per participant).
- Only real sessions are recorded. Never fill a gap with a guess.

## 1. To do

| When | What | Who |
|---|---|---|
| Before | Find at least 8 volunteers, better 10 in case someone does not come. Aged 18 or older, not team members, ideally planning to study abroad. Invitation: section 2 | Both |
| Before | Check on https://stepup.website that the advisor answers "What IELTS score do I need?" for New York University with a source | Artur |
| Before | Hold one trial session with a friend to check the timing. Do not record it, and do not count that person among the 8 | Both |
| During | One participant at a time, about 30 minutes: sections 3 to 6 | One moderator; a second person may take the notes |
| The same day | Enter the two CSV files: section 7 | The moderator |
| After all | Compute the score, commit the records and the result, delete the test accounts: section 8 | Artur, Dinara |

Hold the sessions before 15 February 2027: after that day the Johns Hopkins deadline used in task 4 has passed. Do not update the site between the first and the last session, so that everyone tests the same version.

## 2. Invitation

> Привет! Мы делаем дипломный проект Pathly: сайт, который помогает готовиться к поступлению за границу. Ищем людей от 18 лет, которые за 30 минут попробуют сайт и ответят на 10 коротких вопросов. Проверяем сайт, а не вас. Имя, почту и оценки не записываем. Когда тебе удобно?

## 3. Prepare each session (5 minutes)
1. Give the participant the next code: `P01`, `P02` and so on. Keep no list that links codes to names.
2. Open a new private browser window at https://stepup.website on a laptop and choose the language the participant prefers.
3. Put the background card and the task cards (section 5) on the table. Have a timer and a copy of the note sheet (section 6).
4. Test account: e-mail `ux-p01@example.com` (with the participant's number) and a password you make up for this session. Never use the participant's own e-mail or a password they use elsewhere.

## 4. Introduction (read aloud, 3 minutes)

> Спасибо, что пришли. Сегодня мы проверяем сайт, а не вас: если что-то не получается, это проблема сайта.
>
> Вы выполните пять заданий, потом ответите на десять вопросов. Это займёт около 30 минут. Пожалуйста, говорите вслух, что вы ищете и что вам непонятно. Я не буду подсказывать, пока вы не попросите.
>
> Мы записываем только время, ошибки и ваши ответы под кодом, без имени. Видео и звук не записываем. Результаты без имён будут открыто опубликованы в нашем дипломном проекте. Вводите только данные с карточки, не свои. То, что вы напишете в чатах, обрабатывает ИИ-модель.
>
> Участие добровольное: можно остановиться в любой момент, и тогда мы удалим ваши записи. Вам есть 18 лет, и вы согласны участвовать?

Start only after a clear "yes" to both questions. The consent is spoken, because a signature would be personal data. If the participant stops, delete their rows.

## 5. The five tasks

Give one card at a time, in this order: each task needs the one before. Start the timer when the participant has finished reading, and stop it when they say they are done or the time limit ends.

**Background card (stays on the table)**

> Вы закончили бакалавриат и хотите в магистратуру (master) по Computer Science в США с осени 2027 года (Fall 2027).
> GPA: 3.4 из 4. IELTS: 6.5. Документы ещё не готовы.
> Почта и пароль для сайта: их даст ведущий.

### Task 1. Sign up and fill in the profile (limit 7 minutes)
> Зарегистрируйтесь на сайте и заполните профиль данными с карточки. Можно через чат с ИИ или через обычную форму. Когда профиль сохранён, скажите «готово».

- **Correct:** the profile is saved with the degree, the goal, the country, GPA 3.4 of 4 and IELTS 6.5.
- Note whether the chat or the form was used. If the chat does not understand Russian, suggest English; this does not count as a hint.

### Task 2. Find programmes and add them (limit 4 minutes)
> Найдите две магистерские программы по Computer Science: в New York University и в Johns Hopkins University. Добавьте обе в свой список.

- **Correct:** both programmes are on the page «Заявки».

### Task 3. Understand the eligibility result (limit 4 minutes)
> Каким требованиям New York University вы сейчас не соответствуете и почему? Ответьте своими словами.

- **Correct:** names IELTS: 6.5 is below the required 7.0. TOEFL is also shown as not met (100 required); naming only IELTS is enough.
- **Wrong:** saying that the "Unknown" requirements (GPA, degree, documents) are not met. Unknown means that the site has no verified value.

### Task 4. Use the roadmap (limit 4 minutes)
> Для Johns Hopkins University: до какого числа нужно подать заявку? Найдите в плане ближайшую задачу и отметьте её выполненной.

- **Correct:** says 15 February 2027 and marks a task that has the earliest date. Several tasks may share that date; any of them is right.

### Task 5. Ask the advisor (limit 4 minutes)
> Узнайте у консультанта на сайте, какой балл IELTS нужен для New York University. Пишите вопрос на английском. Скажите, откуда взят ответ и когда его проверили.

- **Correct:** says 7.0, and finds the source and the verification date under the answer.
- If the participant does not know how to ask in English, give them: `What IELTS score do I need?` This does not count as a hint.

### Rules for the moderator
- Do not explain the site, point at the screen or comment on a choice. If asked, answer: «А как бы вы сделали без меня?»
- After the second request for help, or 60 seconds without progress, give one short hint and count it.
- At the time limit, stop the task kindly, complete it together and go on. The result is `failed`.
- If the site itself breaks, write down what happened, and reload. Do not hide it: it counts as an error.

## 6. Note sheet and questionnaire

Copy this for each participant.

| Task | Result: `done`, `helped` or `failed` | Seconds | Errors | Hints | What happened |
|---|---|---|---|---|---|
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |
| 4 | | | | | |
| 5 | | | | | |

- `done`: correct, without a hint. `helped`: correct, after at least one hint. `failed`: wrong, given up or over the time limit.
- **Error:** a wrong answer, a wrong value saved, a page or button that does not lead to the goal, or a failure of the site. Looking around a page is not an error. Returning to the same wrong page counts again.
- For a task stopped at the limit, write the limit in seconds.

**Questionnaire.** Right after task 5 and before any discussion, the participant rates each sentence from 1 to 5 without the moderator looking over their shoulder. All ten need an answer; if unsure, choose 3.

> Оцените каждое утверждение: 1 – совсем не согласен(на), 5 – полностью согласен(на).

| No. | Statement (Brooke, 1996) | Russian text for the participant |
|---|---|---|
| 1 | I think that I would like to use this system frequently | Думаю, я хотел(а) бы часто пользоваться этим сайтом |
| 2 | I found the system unnecessarily complex | Сайт показался мне излишне сложным |
| 3 | I thought the system was easy to use | Мне показалось, что сайтом легко пользоваться |
| 4 | I think that I would need the support of a technical person to be able to use this system | Думаю, мне понадобилась бы помощь технического специалиста, чтобы пользоваться сайтом |
| 5 | I found the various functions in this system were well integrated | Разные функции сайта хорошо связаны между собой |
| 6 | I thought there was too much inconsistency in this system | На сайте слишком много несогласованного |
| 7 | I would imagine that most people would learn to use this system very quickly | Думаю, большинство людей быстро научится пользоваться этим сайтом |
| 8 | I found the system very cumbersome to use | Пользоваться сайтом было очень неудобно |
| 9 | I felt very confident using the system | Я чувствовал(а) себя уверенно, пользуясь сайтом |
| 10 | I needed to learn a lot of things before I could get going with this system | Мне пришлось многому научиться, прежде чем я смог(ла) начать пользоваться сайтом |

The Russian text is the team's own translation, not a validated one. State this as a limitation in the report.

Then ask, and add the answers to the notes:
> Что было самым неудобным? Что понравилось? Чего не хватило?

## 7. Enter the records

`records/sessions.csv`, one row per participant:

| Column | Value |
|---|---|
| `participant` | `P01`, `P02`… |
| `date` | Day of the session, for example 2027-01-12 |
| `consent` | `yes` (without it there is no session) |
| `device` | `laptop`, `phone` or `tablet` |
| `language` | Language of the site: `ru`, `en` or `kk` |
| `q1` to `q10` | The ratings exactly as given, 1 to 5. Do not reverse the even ones; the script does it |

`records/tasks.csv`, five rows per participant: `participant`, `task` (1 to 5), `result`, `seconds`, `errors`, `hints`, `note`.

**Never write** a name, e-mail, phone number, university, workplace, age or anything else that could identify someone, in `note` either. The repository is public.

## 8. Compute the score and finish
```
python3 evaluation/usability/score.py                 # check the records and show the result
python3 evaluation/usability/score.py --out evaluation/results/usability-sus.json
```
The script refuses records with mistakes, and saves a result only when at least 8 participants are complete. SUS: odd statements give the rating minus 1, even ones 5 minus the rating; the sum times 2.5 is a score from 0 to 100, which is not a percentage.

1. Commit both CSV files and the result, and describe the main problems found in `docs/evaluation.md`.
2. Delete the test accounts on the server; deleting a user removes their data too:
   ```
   DELETE FROM users WHERE email LIKE 'ux-p%@example.com';
   ```
3. Report the limitations: a small group, volunteers the team knows, an invented background and an unvalidated translation.

DIP-75 is done when the raw records and the score are in the repository.
