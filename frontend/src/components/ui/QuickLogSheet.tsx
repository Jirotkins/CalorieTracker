import { useState, useEffect } from "react";
import { Trash2 } from "lucide-react";
import { ActionSheet } from "./ActionSheet";
import { Button } from "./Button";
import { Input } from "./Input";
import { ChoicePill } from "./LogAmountSheet";
import { api } from "../../services/api";
import { type LogItemResponse, type QuickEntry, MEAL_TYPES, MEAL_LABELS } from "../../types/meal";
import { toLocalDateString } from "../../utils/date";
import { useToast } from "../../hooks/useToast";

// Pole formuláře (vše jako text, aby šlo psát i desetinnou čárku)
interface FormValues {
    name: string;
    grams: string;
    calories: string;
    protein: string;
    carbs: string;
    sugar: string;
    fat: string;
    saturates: string;
    salt: string;
}

const EMPTY_FORM: FormValues = {
    name: "", grams: "", calories: "", protein: "", carbs: "", sugar: "", fat: "", saturates: "", salt: "",
};

// Makra v mřížce: klíč formuláře → popisek a klíč na 100 g v API
const MACRO_FIELDS = [
    { key: "protein", label: "Bílkoviny", apiKey: "protein_per_100g" },
    { key: "carbs", label: "Sacharidy", apiKey: "carbs_per_100g" },
    { key: "fat", label: "Tuky", apiKey: "fat_per_100g" },
    { key: "sugar", label: "Cukry", apiKey: "sugar_per_100g" },
    { key: "saturates", label: "Nasycené", apiKey: "saturates_per_100g" },
    { key: "salt", label: "Sůl", apiKey: "salt_per_100g" },
] as const;

// iOS s českou klávesnicí píše desetinnou čárku → převést na tečku
function parseNumber(value: string): number {
    return parseFloat(value.replace(",", ".")) || 0;
}

// Číslo do formuláře (0 u nevyplněného makra nechá pole prázdné)
function toField(value: number | undefined): string {
    return value ? String(value) : "";
}

// Předvyplnění formuláře z rychlého zápisu (úprava záznamu, později AI odhad)
function formFromEntry(entry: Partial<QuickEntry>, grams?: number): FormValues {
    return {
        name: entry.name ?? "",
        grams: toField(grams),
        calories: toField(entry.calories_per_100g),
        protein: toField(entry.protein_per_100g),
        carbs: toField(entry.carbs_per_100g),
        sugar: toField(entry.sugar_per_100g),
        fat: toField(entry.fat_per_100g),
        saturates: toField(entry.saturates_per_100g),
        salt: toField(entry.salt_per_100g),
    };
}

interface Props {
    isOpen: boolean;
    mealType: string;
    selectedDate: Date;
    // Vyplněno = úprava existujícího rychlého zápisu (PUT/DELETE místo POST)
    existingLog?: LogItemResponse | null;
    // Předvyplněné hodnoty nového zápisu (např. název z vyhledávání)
    initialEntry?: Partial<QuickEntry>;
    initialGrams?: number;
    // Režim konceptu (úprava položky AI odhadu): místo uložení do API jen vrátí hodnoty
    onSubmitDraft?: (entry: QuickEntry, grams: number) => void;
    onClose: () => void;
    // Zavolá se po přidání, úpravě i smazání záznamu
    onLogAdded: () => void;
}

export function QuickLogSheet({ isOpen, mealType, selectedDate, existingLog, initialEntry, initialGrams, onSubmitDraft, onClose, onLogAdded }: Props) {
    const [form, setForm] = useState<FormValues>(EMPTY_FORM);
    const [selectedMealType, setSelectedMealType] = useState(mealType);
    const [isLoading, setIsLoading] = useState(false);
    const [isDeleting, setIsDeleting] = useState(false);
    // První klik na "Smazat" jen žádá o potvrzení
    const [confirmDelete, setConfirmDelete] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const { showToast } = useToast();

    const isEditing = !!existingLog;

    // Při otevření předvyplní hodnoty záznamu (úprava) nebo předané hodnoty (nový zápis)
    useEffect(() => {
        if (!isOpen) return;
        if (existingLog?.custom) {
            setForm(formFromEntry(existingLog.custom, existingLog.amount_grams));
        } else {
            setForm(formFromEntry(initialEntry ?? {}, initialGrams));
        }
        setSelectedMealType(existingLog?.meal_type ?? mealType);
        setConfirmDelete(false);
        setError(null);
    }, [isOpen, existingLog, initialEntry, initialGrams, mealType]);

    const setField = (key: keyof FormValues, value: string) => {
        setError(null);
        setForm((prev) => ({ ...prev, [key]: value }));
    };

    const gramsNum = parseNumber(form.grams);
    // Živý přepočet celkových kcal za zadané gramy
    const totalKcal = Math.round((parseNumber(form.calories) * gramsNum) / 100);

    const handleSave = async () => {
        const name = form.name.trim();
        if (!name) {
            setError("Zadej název jídla.");
            return;
        }
        if (gramsNum <= 0) {
            setError("Zadej kladné množství gramů.");
            return;
        }

        // Hodnoty na 100 g pro API (kalorie celé číslo)
        const custom: QuickEntry = {
            name,
            calories_per_100g: Math.round(parseNumber(form.calories)),
            ...Object.fromEntries(MACRO_FIELDS.map((f) => [f.apiKey, parseNumber(form[f.key])])),
        } as QuickEntry;

        if (onSubmitDraft) {
            onSubmitDraft(custom, Math.round(gramsNum));
            return;
        }

        setIsLoading(true);
        setError(null);

        try {
            if (existingLog) {
                await api.put(`/logs/${existingLog.id}`, {
                    meal_type: selectedMealType,
                    amount_grams: Math.round(gramsNum),
                    custom,
                });
            } else {
                await api.post("/logs/", {
                    meal_type: mealType,
                    amount_grams: Math.round(gramsNum),
                    custom,
                    date_consumed: toLocalDateString(selectedDate),
                });
            }
            showToast(isEditing ? "Změny uloženy" : "Zalogováno");
            onLogAdded();
        } catch {
            setError("Nepodařilo se uložit. Zkontroluj hodnoty a zkus to znovu.");
        } finally {
            setIsLoading(false);
        }
    };

    const handleDelete = async () => {
        if (!existingLog) return;
        if (!confirmDelete) {
            setConfirmDelete(true);
            return;
        }

        setIsDeleting(true);
        setError(null);

        try {
            await api.delete(`/logs/${existingLog.id}`);
            showToast("Záznam smazán");
            onLogAdded();
        } catch {
            setError("Nepodařilo se smazat záznam. Zkus to znovu.");
        } finally {
            setIsDeleting(false);
            setConfirmDelete(false);
        }
    };

    return (
        <ActionSheet
            isOpen={isOpen}
            onClose={onClose}
            title={onSubmitDraft ? "Upravit položku" : isEditing ? "Upravit rychlý zápis" : "Rychlý zápis"}
        >

            {/* Live kcal za zadané množství */}
            <div className="flex flex-col items-center py-2 gap-1">
                <span className="text-5xl font-black text-brand tabular-nums leading-none">
                    {totalKcal}
                </span>
                <span className="text-sm font-semibold text-text-muted uppercase tracking-widest">
                    kcal
                </span>
            </div>

            <Input
                id="quick-log-name"
                label="Název"
                placeholder="Např. Popcorn v kině"
                value={form.name}
                onChange={(e) => setField("name", e.target.value)}
            />

            <div className="grid grid-cols-2 gap-3">
                <Input
                    id="quick-log-grams"
                    label="Snědeno (g)"
                    type="text"
                    inputMode="decimal"
                    placeholder="0"
                    value={form.grams}
                    onChange={(e) => setField("grams", e.target.value)}
                />
                <Input
                    id="quick-log-calories"
                    label="kcal / 100 g"
                    type="text"
                    inputMode="decimal"
                    placeholder="0"
                    value={form.calories}
                    onChange={(e) => setField("calories", e.target.value)}
                />
            </div>

            {/* Makra na 100 g (nepovinná) */}
            <span className="text-xs font-bold text-text-muted uppercase tracking-wider ml-1 mt-1">
                Makra na 100 g (g)
            </span>
            <div className="grid grid-cols-3 gap-3">
                {MACRO_FIELDS.map((field) => (
                    <Input
                        key={field.key}
                        id={`quick-log-${field.key}`}
                        label={field.label}
                        type="text"
                        inputMode="decimal"
                        placeholder="0"
                        value={form[field.key]}
                        onChange={(e) => setField(field.key, e.target.value)}
                    />
                ))}
            </div>

            {/* Přesun do jiného jídla dne (jen při úpravě) */}
            {isEditing && (
                <div className="flex flex-col">
                    <span className="block text-sm font-medium text-text-muted mb-1 ml-1">Jídlo dne</span>
                    <div className="flex flex-wrap gap-2">
                        {MEAL_TYPES.map((type) => (
                            <ChoicePill
                                key={type}
                                isActive={selectedMealType === type}
                                onClick={() => setSelectedMealType(type)}
                            >
                                {MEAL_LABELS[type]}
                            </ChoicePill>
                        ))}
                    </div>
                </div>
            )}

            {/* Chybová hláška */}
            {error && (
                <p className="text-sm text-red-400 font-medium text-center">{error}</p>
            )}

            <Button onClick={handleSave} isLoading={isLoading} disabled={isDeleting}>
                {onSubmitDraft ? "Použít" : isEditing ? "Uložit změny" : "Zalogovat"}
            </Button>

            {/* Smazání záznamu (jen při úpravě, s potvrzením druhým klikem) */}
            {isEditing && (
                <button
                    type="button"
                    onClick={handleDelete}
                    disabled={isDeleting || isLoading}
                    className={`w-full py-3 px-4 rounded-xl font-semibold flex justify-center items-center gap-2 transition-colors disabled:opacity-70 ${confirmDelete
                        ? "bg-red-500 text-white"
                        : "bg-red-500/10 text-red-500 hover:bg-red-500/20"
                        }`}
                >
                    <Trash2 size={18} />
                    {isDeleting ? "Mažu..." : confirmDelete ? "Opravdu smazat?" : "Smazat záznam"}
                </button>
            )}

        </ActionSheet>
    );
}
