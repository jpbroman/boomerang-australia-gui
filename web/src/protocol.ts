export interface Choice {
  id: string;
  label: string;
  attributes: Record<string, string>;
}

export interface Prompt {
  id: string;
  title: string;
  mode: 'cards' | 'buttons' | 'text';
  choices: Choice[];
  allowText: boolean;
}

export type UiEvent =
  | { type: 'message'; text: string }
  | { type: 'prompt'; prompt: Prompt }
  | { type: 'finish'; text: string }
  | { type: 'error'; text: string };
