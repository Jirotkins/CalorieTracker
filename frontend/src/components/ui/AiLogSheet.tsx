import { useState, useEffect, useRef, useCallback, type ChangeEvent } from "react";
import axios from "axios";
import { Sparkles, Loader2, Trash2, Camera, X } from "lucide-react";
import { ActionSheet } from "./ActionSheet";
import { Button } from "./Button";
import { QuickLogSheet } from "./QuickLogSheet";
import { api } from "../../services/api";
import { type AiEstimateItem, type AiEstimateResponse } from "../../types/ai";
import { type QuickEntry } from "../../types/meal";
import { toLocalDateString } from "../../utils/date";
import { resizeImageForUpload, blobToDataUrl } from "../../utils/image";

// Delší strana fotky pro AI (server ji stejně zmenší na 1024 px) — rychlejší odeslání
const AI_PHOTO_MAX_DIMENSION = 1024;
import { useToast } from "../../hooks/useToast";

// Celkové hodnoty položky za odhadnuté gramy
function totalsFor(item: AiEstimateItem) {
    const ratio = item.grams / 100;
    return {
        kcal: Math.round(item.calories_per_100g * ratio),
        protein: (item.protein_per_100g * ratio).toFixed(1),
        carbs: (item.carbs_per_100g * ratio).toFixed(1),
        fat: (item.fat_per_100g * ratio).toFixed(1),
    };
}

// Rozdělí položku odhadu na rychlý zápis (custom) a gramy pro POST /logs/
function splitItem({ grams, ...entry }: AiEstimateItem): { entry: QuickEntry; grams: number } {
    return { entry, grams };
}

interface Props {
    isOpen: boolean;
    mealType: string;
    selectedDate: Date;
    // Předvyplněný popis (např. z vyhledávání) → odhad se spustí hned po otevření
    initialText?: string;
    onClose: () => void;
    onLogAdded: () => void;
}

export function AiLogSheet({ isOpen, mealType, selectedDate, initialText, onClose, onLogAdded }: Props) {
    const [text, setText] = useState("");
    // Fotka jídla jako data URL (zmenšená v telefonu), null = bez fotky
    const [photo, setPhoto] = useState<string | null>(null);
    const [isPreparingPhoto, setIsPreparingPhoto] = useState(false);
    const [items, setItems] = useState<AiEstimateItem[]>([]);
    const [isEstimating, setIsEstimating] = useState(false);
    const [elapsed, setElapsed] = useState(0);
    const [isSaving, setIsSaving] = useState(false);
    const [error, setError] = useState<string | null>(null);
    // Index položky upravované v QuickLogSheet (null = nic se neupravuje)
    const [editingIndex, setEditingIndex] = useState<number | null>(null);
    const abortRef = useRef<AbortController | null>(null);
    const { showToast } = useToast();

    const cancelEstimate = useCallback(() => {
        abortRef.current?.abort();
        abortRef.current = null;
        setIsEstimating(false);
    }, []);

    const estimate = useCallback(async (description: string, image: string | null = null) => {
        if (!image && description.trim().length < 2) {
            setError("Popiš, co jsi jedl, nebo přidej fotku.");
            return;
        }

        abortRef.current?.abort();
        const controller = new AbortController();
        abortRef.current = controller;

        setIsEstimating(true);
        setError(null);
        setItems([]);

        try {
            const res = await api.post<AiEstimateResponse>(
                "/ai/estimate",
                { text: description.trim(), image },
                { signal: controller.signal }
            );
            setItems(res.data.items);
        } catch (err) {
            // Zrušeno uživatelem → bez chybové hlášky
            if (axios.isCancel(err)) return;
            const detail = axios.isAxiosError(err) ? err.response?.data?.detail : null;
            setError(typeof detail === "string" ? detail : "Odhad se nepovedl. Zkus to znovu.");
        } finally {
            // Jen pokud mezitím nezačal jiný odhad
            if (abortRef.current === controller) {
                abortRef.current = null;
                setIsEstimating(false);
            }
        }
    }, []);

    // Při otevření předvyplní popis (a rovnou odhadne); při zavření zruší běžící odhad
    useEffect(() => {
        if (!isOpen) {
            cancelEstimate();
            return;
        }
        setText(initialText ?? "");
        setPhoto(null);
        setItems([]);
        setError(null);
        setEditingIndex(null);
        if (initialText) estimate(initialText);
    }, [isOpen, initialText, estimate, cancelEstimate]);

    // Počítadlo sekund během odhadu (AI může odpovídat i 20 s)
    useEffect(() => {
        if (!isEstimating) return;
        setElapsed(0);
        const timer = setInterval(() => setElapsed((s) => s + 1), 1000);
        return () => clearInterval(timer);
    }, [isEstimating]);

    // Vybraná fotka (foťák nebo galerie) → zmenšit v telefonu a uložit jako data URL
    const handlePhotoSelected = async (e: ChangeEvent<HTMLInputElement>) => {
        const file = e.target.files?.[0];
        // Reset inputu, aby šla stejná fotka vybrat znovu
        e.target.value = "";
        if (!file) return;

        setIsPreparingPhoto(true);
        setError(null);
        try {
            const resized = await resizeImageForUpload(file, AI_PHOTO_MAX_DIMENSION);
            setPhoto(await blobToDataUrl(resized));
        } catch {
            setError("Fotku se nepodařilo načíst. Zkus jinou.");
        } finally {
            setIsPreparingPhoto(false);
        }
    };

    // Zaloguje položky jednu po druhé; zalogované hned odebere, aby opakování nevytvořilo duplicity
    const handleLogAll = async () => {
        setIsSaving(true);
        setError(null);
        let remaining = [...items];

        try {
            for (const item of items) {
                const { entry, grams } = splitItem(item);
                await api.post("/logs/", {
                    meal_type: mealType,
                    amount_grams: grams,
                    custom: entry,
                    date_consumed: toLocalDateString(selectedDate),
                });
                remaining = remaining.slice(1);
            }
            showToast(items.length > 1 ? `Zalogováno (${items.length} položky)` : "Zalogováno");
            onLogAdded();
        } catch {
            setItems(remaining);
            setError("Nepodařilo se zalogovat všechno. Zbylé položky zkus zalogovat znovu.");
        } finally {
            setIsSaving(false);
        }
    };

    const handleDraftSaved = (entry: QuickEntry, grams: number) => {
        if (editingIndex === null) return;
        setItems((prev) => prev.map((item, i) => (i === editingIndex ? { ...entry, grams } : item)));
        setEditingIndex(null);
    };

    const editingItem = editingIndex !== null ? items[editingIndex] : null;
    const totalKcal = items.reduce((sum, item) => sum + totalsFor(item).kcal, 0);

    return (
        <>
            <ActionSheet isOpen={isOpen} onClose={onClose} title="Popsat jídlo (AI)">

                {/* Fotka jídla (nepovinná) — náhled s odebráním, nebo tlačítko pro výběr */}
                {photo ? (
                    <div className="relative self-center">
                        <img src={photo} alt="Fotka jídla" className="h-40 max-w-full rounded-2xl object-cover shadow-md" />
                        <button
                            type="button"
                            onClick={() => setPhoto(null)}
                            disabled={isEstimating}
                            className="absolute top-2 right-2 p-1.5 rounded-full bg-black/60 text-white active:scale-90 transition-all"
                            aria-label="Odebrat fotku"
                        >
                            <X size={16} />
                        </button>
                    </div>
                ) : (
                    <label
                        className={`w-full flex items-center justify-center gap-2 py-3 px-4 rounded-xl border-2 border-dashed
                            border-brand/40 text-brand font-semibold cursor-pointer active:scale-[0.98] transition-all
                            ${isPreparingPhoto || isEstimating ? "opacity-60 pointer-events-none" : ""}`}
                    >
                        {isPreparingPhoto ? <Loader2 size={18} className="animate-spin" /> : <Camera size={18} />}
                        {isPreparingPhoto ? "Připravuji fotku…" : "Vyfotit / vybrat fotku"}
                        {/* Bez capture → iOS nabídne foťák i galerii */}
                        <input type="file" accept="image/*" className="hidden" onChange={handlePhotoSelected} />
                    </label>
                )}

                {/* Volný popis jídla (u fotky jen nepovinné upřesnění) */}
                <div className="flex flex-col">
                    <label htmlFor="ai-log-text" className="block text-sm font-medium text-text-muted mb-1 ml-1">
                        {photo ? "Upřesnění (nepovinné)" : "Co jsi jedl?"}
                    </label>
                    <textarea
                        id="ai-log-text"
                        rows={photo ? 2 : 3}
                        maxLength={500}
                        placeholder={photo
                            ? "Např. snědl jsem jen polovinu"
                            : "Např. velký slaný popcorn v kině a půllitr coly"}
                        value={text}
                        onChange={(e) => {
                            setError(null);
                            setText(e.target.value);
                        }}
                        className="w-full px-4 py-3 rounded-xl bg-surface-hover border border-transparent resize-none
                            focus:border-brand focus:ring-2 focus:ring-brand/20 outline-none transition-all
                            duration-200 text-text-main placeholder-text-muted/50"
                    />
                </div>

                {/* Odhad / průběh s možností zrušit */}
                {isEstimating ? (
                    <div className="flex items-center justify-between gap-3 p-4 rounded-2xl bg-brand/10">
                        <div className="flex items-center gap-3">
                            <Loader2 size={22} className="text-brand animate-spin" />
                            <div className="flex flex-col">
                                <span className="font-semibold text-text-main">Odhaduji…</span>
                                <span className="text-xs text-text-muted tabular-nums">{elapsed} s (obvykle do 20 s)</span>
                            </div>
                        </div>
                        <button
                            type="button"
                            onClick={cancelEstimate}
                            className="px-3 py-2 rounded-full bg-surface text-text-muted text-sm font-semibold active:scale-95 transition-all"
                        >
                            Zrušit
                        </button>
                    </div>
                ) : (
                    <button
                        type="button"
                        onClick={() => estimate(text, photo)}
                        disabled={isSaving || isPreparingPhoto}
                        className="w-full flex items-center justify-center gap-2 py-3 px-4 rounded-xl
                            bg-brand/10 text-brand font-semibold active:scale-[0.98] transition-all disabled:opacity-60"
                    >
                        <Sparkles size={18} />
                        {items.length > 0 ? "Odhadnout znovu" : "Odhadnout"}
                    </button>
                )}

                {/* Výsledky odhadu — klik upraví položku, koš ji odebere */}
                {items.length > 0 && (
                    <div className="flex flex-col gap-2">
                        <div className="flex items-center justify-between ml-1 mt-1">
                            <span className="text-xs font-bold text-text-muted uppercase tracking-wider">
                                Odhad (klikni pro úpravu)
                            </span>
                            <span className="text-sm font-bold text-brand tabular-nums">{totalKcal} kcal</span>
                        </div>
                        {items.map((item, index) => {
                            const totals = totalsFor(item);
                            return (
                                <div
                                    key={index}
                                    onClick={() => setEditingIndex(index)}
                                    className="flex items-center gap-3 p-3 rounded-2xl bg-surface-hover cursor-pointer active:scale-[0.98] transition-all"
                                >
                                    <div className="flex-1 min-w-0">
                                        <p className="font-bold text-text-main text-sm leading-tight truncate">{item.name}</p>
                                        <div className="flex gap-2 text-[13px] mt-0.5">
                                            <span className="text-brand font-semibold">{item.grams} g</span>
                                            <span className="text-text-muted">{totals.kcal} kcal</span>
                                        </div>
                                        <div className="flex gap-2 text-[11px] font-semibold mt-0.5">
                                            <span className="text-protein">B: {totals.protein}g</span>
                                            <span className="text-carbs">S: {totals.carbs}g</span>
                                            <span className="text-fats">T: {totals.fat}g</span>
                                        </div>
                                    </div>
                                    <button
                                        type="button"
                                        onClick={(e) => {
                                            e.stopPropagation();
                                            setItems((prev) => prev.filter((_, i) => i !== index));
                                        }}
                                        className="p-2 text-text-muted active:text-red-500 transition-colors"
                                        aria-label="Odebrat položku"
                                    >
                                        <Trash2 size={18} />
                                    </button>
                                </div>
                            );
                        })}
                        <p className="text-[11px] text-text-muted text-center mt-1">
                            Hodnoty jsou jen odhad AI — zkontroluj hlavně gramy.
                        </p>
                    </div>
                )}

                {/* Chybová hláška */}
                {error && (
                    <p className="text-sm text-red-400 font-medium text-center">{error}</p>
                )}

                {items.length > 0 && (
                    <Button onClick={handleLogAll} isLoading={isSaving} disabled={isEstimating}>
                        {items.length > 1 ? `Zalogovat vše (${items.length})` : "Zalogovat"}
                    </Button>
                )}
            </ActionSheet>

            {/* Úprava jedné položky odhadu (stejný formulář jako rychlý zápis, ale bez uložení) */}
            <QuickLogSheet
                isOpen={editingItem !== null}
                mealType={mealType}
                selectedDate={selectedDate}
                initialEntry={editingItem ?? undefined}
                initialGrams={editingItem?.grams}
                onSubmitDraft={handleDraftSaved}
                onClose={() => setEditingIndex(null)}
                onLogAdded={() => setEditingIndex(null)}
            />
        </>
    );
}
