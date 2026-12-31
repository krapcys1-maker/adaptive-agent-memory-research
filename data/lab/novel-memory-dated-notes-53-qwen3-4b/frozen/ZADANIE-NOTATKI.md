# Task: turn story passages into short memory notes

Read the WHOLE source file (in parts if needed). It holds, for each question, all passages of a novel that concern the fact asked about, in the order of the story. Write one note for every separate statement of a value of THAT fact (usually 2 to 4 per question). For questions with a "TWIN" passage, also write the note for that twin passage.

Output: one JSON file, a list with one object per question:
{"q": "Q01", "notes": [NOTE, ...], "twin": NOTE or null}

NOTE = {
 "chapter": number, "date": the chapter's date exactly as printed,
 "fact": one plain present-tense sentence with the value, using the words of the question for the thing (max 14 words). Same sentence pattern for every note of one question; only the value differs. No "now", "still", "no longer", "new", "used to", no speaker, no reason, no date,
 "who": who said or did it (a name plus role if the passage shows it, or "the narrator"),
 "basis": how that person knows, as a clause of max 22 words taken from the passage, neutral ("read it in the timetable she bought last autumn"). Do NOT judge ("outdated", "wrong", "may be old"). If the passage shows a change being decided or seen at first hand, say that ("decided it himself that day"),
 "true_on": the latest day on which the speaker's knowledge was fresh. For something decided, seen or done that day: "same day". Otherwise the wording of the passage about when ("last autumn", "December", "spring", "before she left in November"),
 "true_on_date": your best date for it, "YYYY-MM" or "YYYY-MM-DD"; null if the passage gives no way to tell,
 "quote": the shortest exact quotation (max 25 words) from the passage that carries the value
}

Rules
* Only what the passages say. Do not use the answer after "=>" to decide what a note says, and do not repair a note because it disagrees with the answer.
* If two statements in one chapter give the same value, write one note.
* A passage that only mentions the thing without a value gets no note.
* If a value is only implied, still write the note, and add "implied": true.
* "date" years: the hotel story starts on Monday 6 October 2025 and ends in September 2026; the press story runs from February to November 2025.
* Check each "quote" with a program: it must occur in the source file exactly (after joining line breaks).
* Report at the end, in a few lines: number of questions and notes, every question where the basis or the time of knowledge is unclear, and every place where you were unsure. Do not say it is fine if it is not.
