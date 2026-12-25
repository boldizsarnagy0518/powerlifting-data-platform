// What the page calls each jump size. The names on the left are the groups in the data file, and
// they stay as they are. A label is the usual jump of its group. The table also shows the limits.

export const JUMPS = {
  "up to 2.5 kg": { label: "2.5 kg", words: "about 2.5 kg", limits: "more than 0, up to 2.5" },
  ">2.5 to 5 kg": { label: "5 kg", words: "about 5 kg", limits: "more than 2.5, up to 5" },
  ">5 to 7.5 kg": { label: "7.5 kg", words: "about 7.5 kg", limits: "more than 5, up to 7.5" },
  ">7.5 to 10 kg": { label: "10 kg", words: "about 10 kg", limits: "more than 7.5, up to 10" },
  ">10 to 15 kg": { label: "12.5–15 kg", words: "about 12.5 to 15 kg", limits: "more than 10, up to 15" },
  "over 15 kg": { label: "over 15 kg", words: "more than 15 kg" },
  "same weight": { label: "same weight" },
  "up to 5 kg more": { label: "2.5 or 5 kg more", words: "about 2.5 or 5 kg", limits: "more than 0, up to 5" },
  "over 5 kg more": { label: "over 5 kg more", words: "more than 5 kg" },
};
