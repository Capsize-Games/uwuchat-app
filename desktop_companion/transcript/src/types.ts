export type Message = {
  role: string; content: string; created_at?: string;
  conversation_row_id?: number | string;
  generated_image_id?: string; generated_image_prompt?: string;
  generated_image_model?: string; image_data_url?: string;
};
