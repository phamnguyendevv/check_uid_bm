from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from filter_uids import (
    count_uids_by_line_from_text,
    count_users_by_bm_from_text,
    detect_input_mode_from_text,
    filter_excluded_numbers_from_text,
    filter_uids_from_text,
)


class UidToolApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()

        self.title("Check UID in BM")
        self.geometry("920x760")
        self.minsize(840, 660)

        self.mode = tk.StringVar(value="bm-users")
        self.from_index = tk.StringVar()
        self.to_index = tk.StringVar()
        self.status = tk.StringVar(value="San sang.")

        self._build_ui()

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        main = ttk.Frame(self, padding=14)
        main.grid(row=0, column=0, sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.rowconfigure(0, weight=2)
        main.rowconfigure(3, weight=1)
        main.rowconfigure(5, weight=2)

        input_frame = ttk.LabelFrame(main, text="Du lieu input", padding=10)
        input_frame.grid(row=0, column=0, sticky="nsew", pady=(0, 12))
        input_frame.columnconfigure(0, weight=1)
        input_frame.rowconfigure(1, weight=1)

        ttk.Label(
            input_frame,
            text="Dan day so goc vao day thay cho file input.txt.",
        ).grid(row=0, column=0, sticky="w", pady=(0, 6))

        input_text_frame = ttk.Frame(input_frame)
        input_text_frame.grid(row=1, column=0, sticky="nsew")
        input_text_frame.columnconfigure(0, weight=1)
        input_text_frame.rowconfigure(0, weight=1)

        self.input_text = tk.Text(input_text_frame, wrap="none", height=10, undo=False)
        self.input_text.grid(row=0, column=0, sticky="nsew")

        input_y_scroll = ttk.Scrollbar(input_text_frame, orient="vertical", command=self.input_text.yview)
        input_y_scroll.grid(row=0, column=1, sticky="ns")
        self.input_text.configure(yscrollcommand=input_y_scroll.set)

        input_x_scroll = ttk.Scrollbar(input_text_frame, orient="horizontal", command=self.input_text.xview)
        input_x_scroll.grid(row=1, column=0, sticky="ew")
        self.input_text.configure(xscrollcommand=input_x_scroll.set)

        options = ttk.LabelFrame(main, text="Che do xu ly", padding=10)
        options.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        options.columnconfigure(5, weight=1)

        ttk.Radiobutton(options, text="Loc user BM", variable=self.mode, value="bm-users").grid(row=0, column=0, sticky="w", padx=(0, 14))
        ttk.Radiobutton(options, text="Loai so da nhap", variable=self.mode, value="exclude-numbers").grid(row=0, column=1, sticky="w", padx=(0, 14))
        ttk.Radiobutton(options, text="Tu dong", variable=self.mode, value="auto").grid(row=0, column=2, sticky="w", padx=(0, 14))
        ttk.Radiobutton(options, text="Loc UID theo so thu tu", variable=self.mode, value="filter").grid(row=0, column=3, sticky="w", padx=(0, 14))
        ttk.Radiobutton(options, text="Dem UID tren moi dong", variable=self.mode, value="count-lines").grid(row=0, column=4, sticky="w")

        range_frame = ttk.Frame(options)
        range_frame.grid(row=1, column=0, columnspan=6, sticky="w", pady=(12, 0))

        ttk.Label(range_frame, text="Tu so").grid(row=0, column=0, sticky="w")
        ttk.Entry(range_frame, textvariable=self.from_index, width=10).grid(row=0, column=1, padx=(6, 14))
        ttk.Label(range_frame, text="Den so").grid(row=0, column=2, sticky="w")
        ttk.Entry(range_frame, textvariable=self.to_index, width=10).grid(row=0, column=3, padx=(6, 14))
        ttk.Label(range_frame, text="Dung cho che do loc UID theo so thu tu.").grid(row=0, column=4, sticky="w")

        exclude_frame = ttk.LabelFrame(main, text="So can loai bo / BM can loc", padding=10)
        exclude_frame.grid(row=3, column=0, sticky="nsew", pady=(0, 12))
        exclude_frame.columnconfigure(0, weight=1)
        exclude_frame.rowconfigure(1, weight=1)

        ttk.Label(
            exclude_frame,
            text="Voi 'Loc user BM', nhap BM ID can dem. Voi 'Loai so da nhap', dan cac so can xoa khoi input.",
        ).grid(row=0, column=0, sticky="w", pady=(0, 6))

        exclude_text_frame = ttk.Frame(exclude_frame)
        exclude_text_frame.grid(row=1, column=0, sticky="nsew")
        exclude_text_frame.columnconfigure(0, weight=1)
        exclude_text_frame.rowconfigure(0, weight=1)

        self.exclude_text = tk.Text(exclude_text_frame, wrap="word", height=5, undo=False)
        self.exclude_text.grid(row=0, column=0, sticky="nsew")

        exclude_scroll = ttk.Scrollbar(exclude_text_frame, orient="vertical", command=self.exclude_text.yview)
        exclude_scroll.grid(row=0, column=1, sticky="ns")
        self.exclude_text.configure(yscrollcommand=exclude_scroll.set)

        actions = ttk.Frame(main)
        actions.grid(row=4, column=0, sticky="ew", pady=(0, 12))
        actions.columnconfigure(5, weight=1)

        ttk.Button(actions, text="Chay", command=self._run).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(actions, text="Xoa input", command=self._clear_input).grid(row=0, column=1, padx=(0, 8))
        ttk.Button(actions, text="Xoa o phu", command=self._clear_excluded).grid(row=0, column=2, padx=(0, 8))
        ttk.Button(actions, text="Xoa ket qua", command=self._clear_results).grid(row=0, column=3, padx=(0, 8))
        ttk.Button(actions, text="Copy ket qua", command=self._copy_results).grid(row=0, column=4, padx=(0, 8))
        ttk.Label(actions, textvariable=self.status).grid(row=0, column=5, sticky="e")

        result_frame = ttk.LabelFrame(main, text="Ket qua", padding=10)
        result_frame.grid(row=5, column=0, sticky="nsew")
        result_frame.columnconfigure(0, weight=1)
        result_frame.rowconfigure(0, weight=1)

        result_text_frame = ttk.Frame(result_frame)
        result_text_frame.grid(row=0, column=0, sticky="nsew")
        result_text_frame.columnconfigure(0, weight=1)
        result_text_frame.rowconfigure(0, weight=1)

        self.result_text = tk.Text(result_text_frame, wrap="none", height=12, undo=False)
        self.result_text.grid(row=0, column=0, sticky="nsew")

        result_y_scroll = ttk.Scrollbar(result_text_frame, orient="vertical", command=self.result_text.yview)
        result_y_scroll.grid(row=0, column=1, sticky="ns")
        self.result_text.configure(yscrollcommand=result_y_scroll.set)

        result_x_scroll = ttk.Scrollbar(result_text_frame, orient="horizontal", command=self.result_text.xview)
        result_x_scroll.grid(row=1, column=0, sticky="ew")
        self.result_text.configure(xscrollcommand=result_x_scroll.set)

    def _parse_range(self) -> tuple[int | None, int | None]:
        start_text = self.from_index.get().strip()
        end_text = self.to_index.get().strip()

        if not start_text and not end_text:
            return None, None
        if not start_text or not end_text:
            raise ValueError("Hay nhap ca 'Tu so' va 'Den so', hoac bo trong ca hai.")

        try:
            return int(start_text), int(end_text)
        except ValueError as exc:
            raise ValueError("'Tu so' va 'Den so' phai la so nguyen.") from exc

    def _resolve_mode(self, input_text: str, start: int | None, end: int | None) -> str:
        selected_mode = self.mode.get()
        if selected_mode != "auto":
            return selected_mode
        if start is not None or end is not None:
            return "filter"
        return detect_input_mode_from_text(input_text)

    def _run(self) -> None:
        try:
            input_text = self.input_text.get("1.0", tk.END)
            if not input_text.strip():
                raise ValueError("Hay nhap du lieu input tren giao dien.")

            selected_mode = self.mode.get()
            if selected_mode in {"exclude-numbers", "bm-users"}:
                start, end = None, None
                mode = selected_mode
            else:
                start, end = self._parse_range()
                mode = self._resolve_mode(input_text, start, end)

            if mode == "filter":
                result = filter_uids_from_text(input_text, start, end)
                mode_name = "loc UID theo so thu tu"
            elif mode == "bm-users":
                bm_text = self.exclude_text.get("1.0", tk.END)
                if not bm_text.strip():
                    raise ValueError("Hay nhap BM ID can loc.")

                result = count_users_by_bm_from_text(input_text, bm_text)
                mode_name = "loc user BM"
            elif mode == "exclude-numbers":
                excluded_text = self.exclude_text.get("1.0", tk.END)
                if not excluded_text.strip():
                    raise ValueError("Hay nhap danh sach so can loai bo.")

                result = filter_excluded_numbers_from_text(input_text, excluded_text)
                mode_name = "loai so da nhap"
            else:
                result = count_uids_by_line_from_text(input_text)
                mode_name = "dem UID tren moi dong"

            self._show_results(result)
            self.status.set(f"Da chay {mode_name}. Co {len(result)} dong ket qua.")

            if not result:
                messagebox.showinfo("Khong co ket qua", "Khong tim thay UID/so phu hop voi che do da chon.")
        except Exception as exc:
            self.status.set("Co loi.")
            messagebox.showerror("Loi", str(exc))

    def _show_results(self, result: list[str]) -> None:
        self.result_text.delete("1.0", tk.END)
        if result:
            self.result_text.insert(tk.END, "\n".join(result))
            self.result_text.insert(tk.END, "\n")

    def _clear_input(self) -> None:
        self.input_text.delete("1.0", tk.END)
        self.status.set("Da xoa du lieu input.")

    def _clear_excluded(self) -> None:
        self.exclude_text.delete("1.0", tk.END)
        self.status.set("Da xoa o phu.")

    def _clear_results(self) -> None:
        self.result_text.delete("1.0", tk.END)
        self.status.set("Da xoa khung ket qua.")

    def _copy_results(self) -> None:
        content = self.result_text.get("1.0", tk.END).strip()
        if not content:
            self.status.set("Khong co ket qua de copy.")
            return

        self.clipboard_clear()
        self.clipboard_append(content)
        self.status.set("Da copy ket qua.")


def main() -> None:
    app = UidToolApp()
    app.mainloop()


if __name__ == "__main__":
    main()
