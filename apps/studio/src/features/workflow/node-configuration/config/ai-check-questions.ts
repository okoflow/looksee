export interface SuggestedQuestion {
  label: string;
  question: string;
}

export const SUGGESTED_AI_QUESTIONS: readonly SuggestedQuestion[] = [
  { label: "Hard hat and vest?", question: "Is every person wearing a hard hat and a high-visibility vest?" },
  { label: "Door open?", question: "Is the door open?" },
  {
    label: "Real person, not a shadow?",
    question: "Is there a real person in the frame, not a reflection, poster, or shadow?",
  },
  { label: "Bag left unattended?", question: "Is there a bag or object left unattended with no person next to it?" },
];
