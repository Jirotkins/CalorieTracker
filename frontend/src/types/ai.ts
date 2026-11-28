import { type QuickEntry } from "./meal";

// Jedna položka AI odhadu = rychlý zápis + odhad snědených gramů (AiEstimateItem z backendu)
export interface AiEstimateItem extends QuickEntry {
    grams: number;
}

// Odpověď POST /ai/estimate
export interface AiEstimateResponse {
    items: AiEstimateItem[];
    // Který model odpověděl
    model: string;
}
