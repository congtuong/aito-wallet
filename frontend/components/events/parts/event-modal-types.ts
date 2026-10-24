export interface EventFormState {
  title: string;
  description: string;
  start_time: string;
  end_time: string;
  location: string;
}

export const EMPTY_EVENT_FORM: EventFormState = {
  title: "",
  description: "",
  start_time: "",
  end_time: "",
  location: "",
};
