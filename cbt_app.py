import tkinter as tk
from tkinter import messagebox
import random
import json
import os


def get_base_path():
    return os.path.dirname(os.path.abspath(__file__))


def load_json_file(filename, default_data):
    file_path = os.path.join(get_base_path(), filename)

    if not os.path.exists(file_path):
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(default_data, f, ensure_ascii=False, indent=2)
        return default_data

    with open(file_path, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            raise ValueError(f"{filename} 파일 형식이 올바르지 않습니다.")


def save_json_file(filename, data):
    file_path = os.path.join(get_base_path(), filename)
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def validate_question_bank(data):
    if not isinstance(data, dict):
        raise ValueError("questions.json의 최상위 구조는 객체(dict)여야 합니다.")

    for subject, questions in data.items():
        if not isinstance(questions, list):
            raise ValueError(f"'{subject}' 과목의 값은 리스트여야 합니다.")

        for item in questions:
            if not isinstance(item, dict):
                raise ValueError(f"'{subject}' 과목의 각 문제는 객체여야 합니다.")

            if "question" not in item or "answer" not in item:
                raise ValueError(f"'{subject}' 과목 문제에 question 또는 answer 키가 없습니다.")

            if "choices" in item:
                if not isinstance(item["choices"], list):
                    raise ValueError(f"'{subject}' 과목 문제의 choices는 리스트여야 합니다.")
                if len(item["choices"]) < 2:
                    raise ValueError(f"'{subject}' 과목 문제의 choices는 최소 2개 이상이어야 합니다.")
                if item["answer"] not in item["choices"]:
                    raise ValueError(f"'{subject}' 과목 문제의 answer는 choices에 포함되어야 합니다.")


def question_key(question_item):
    choices = question_item.get("choices")
    if isinstance(choices, list):
        choices_key = tuple(str(choice).strip() for choice in choices)
    else:
        choices_key = None

    return (
        str(question_item.get("question", "")).strip(),
        str(question_item.get("answer", "")).strip(),
        choices_key
    )


class CBTApp:
    def __init__(self, root):
        self.root = root
        self.root.title("CBT 학습 프로그램")
        self.root.geometry("1100x900")
        self.root.minsize(980, 820)
        self.root.configure(bg="#f2f2f2")

        try:
            self.question_bank = load_json_file("questions.json", {})
            validate_question_bank(self.question_bank)
            self.excluded_question_bank = load_json_file("excluded_questions.json", {})
            if not isinstance(self.excluded_question_bank, dict):
                raise ValueError("excluded_questions.json의 최상위 구조는 객체(dict)여야 합니다.")
        except Exception as e:
            messagebox.showerror("파일 오류", str(e))
            self.root.destroy()
            return

        self.current_subject = None
        self.current_questions = []
        self.current_question = None
        self.total_questions = 0
        self.current_question_number = 0
        self.current_wrong_count = 0

        self.correct_count = 0
        self.revealed_count = 0
        self.result_history = []

        self.session_finished_early = False
        self.session_status_text = "학습 완료"

        self.choice_buttons = []
        self.current_shuffled_choices = []

        self.build_main_menu()

    def clear_screen(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def normalize_text(self, text):
        return " ".join(str(text).strip().lower().split())

    def get_solved_count(self):
        return len(self.result_history)

    def get_available_questions(self, subject):
        original_questions = self.question_bank.get(subject, [])
        excluded_questions = self.excluded_question_bank.get(subject, [])

        excluded_keys = {question_key(q) for q in excluded_questions}
        available_questions = [q for q in original_questions if question_key(q) not in excluded_keys]
        return available_questions

    def save_excluded_questions(self):
        save_json_file("excluded_questions.json", self.excluded_question_bank)

    def is_multiple_choice(self, question_item):
        return isinstance(question_item.get("choices"), list) and len(question_item.get("choices")) >= 2

    def disable_choice_buttons(self):
        for btn in self.choice_buttons:
            btn.config(state="disabled")

    def enable_choice_buttons(self):
        for btn in self.choice_buttons:
            btn.config(state="normal", bg="white")

    def disable_current_input(self):
        if self.is_multiple_choice(self.current_question):
            self.disable_choice_buttons()
        else:
            self.answer_entry.config(state="disabled")

    def enable_current_input(self):
        if self.is_multiple_choice(self.current_question):
            self.enable_choice_buttons()
        else:
            self.answer_entry.config(state="normal")

    def build_main_menu(self):
        self.clear_screen()

        main_frame = tk.Frame(self.root, bg="#f2f2f2")
        main_frame.pack(expand=True, fill="both", padx=50, pady=50)

        title = tk.Label(
            main_frame,
            text="CBT 학습 프로그램",
            font=("맑은 고딕", 30, "bold"),
            bg="#f2f2f2"
        )
        title.pack(pady=(40, 15))

        guide = tk.Label(
            main_frame,
            text="학습할 과목을 선택하세요",
            font=("맑은 고딕", 17),
            bg="#f2f2f2"
        )
        guide.pack(pady=(0, 35))

        button_frame = tk.Frame(main_frame, bg="#f2f2f2")
        button_frame.pack()

        if not self.question_bank:
            empty_label = tk.Label(
                button_frame,
                text="questions.json에 등록된 과목이 없습니다.",
                font=("맑은 고딕", 15),
                bg="#f2f2f2",
                fg="red"
            )
            empty_label.pack(pady=20)
        else:
            for subject in self.question_bank.keys():
                available_count = len(self.get_available_questions(subject))
                total_count = len(self.question_bank.get(subject, []))

                btn_text = f"{subject} ({available_count}/{total_count})"
                btn = tk.Button(
                    button_frame,
                    text=btn_text,
                    font=("맑은 고딕", 18, "bold"),
                    width=24,
                    height=2,
                    bg="white",
                    command=lambda s=subject: self.start_subject(s)
                )
                btn.pack(pady=12)

        lower_button_frame = tk.Frame(main_frame, bg="#f2f2f2")
        lower_button_frame.pack(pady=25)

        excluded_btn = tk.Button(
            lower_button_frame,
            text="제외한 문제 보기",
            font=("맑은 고딕", 15, "bold"),
            width=18,
            height=2,
            bg="white",
            command=self.build_excluded_questions_screen
        )
        excluded_btn.grid(row=0, column=0, padx=10)

        info = tk.Label(
            main_frame,
            text="문제 수정은 questions.json, 제외 문제는 excluded_questions.json에 저장됩니다.",
            font=("맑은 고딕", 11),
            fg="gray",
            bg="#f2f2f2"
        )
        info.pack(side="bottom", pady=20)

    def start_subject(self, subject):
        questions = self.get_available_questions(subject)

        if not questions:
            messagebox.showwarning("경고", f"{subject} 과목에 출제 가능한 문제가 없습니다.\n제외된 문제를 다시 포함시켜 주세요.")
            return

        self.current_subject = subject
        self.current_questions = questions.copy()
        random.shuffle(self.current_questions)

        self.total_questions = len(self.current_questions)
        self.current_question_number = 0
        self.current_wrong_count = 0

        self.correct_count = 0
        self.revealed_count = 0
        self.result_history = []

        self.session_finished_early = False
        self.session_status_text = "학습 완료"

        self.build_question_screen()
        self.show_next_question()

    def build_question_screen(self):
        self.clear_screen()

        self.main_frame = tk.Frame(self.root, bg="#f2f2f2")
        self.main_frame.pack(expand=True, fill="both", padx=35, pady=25)

        self.main_frame.grid_rowconfigure(3, weight=1)
        self.main_frame.grid_columnconfigure(0, weight=1)

        self.subject_label = tk.Label(
            self.main_frame,
            text="",
            font=("맑은 고딕", 30, "bold"),
            bg="#f2f2f2"
        )
        self.subject_label.grid(row=0, column=0, pady=(10, 8), sticky="n")

        top_info_frame = tk.Frame(self.main_frame, bg="#f2f2f2")
        top_info_frame.grid(row=1, column=0, pady=(0, 20), sticky="n")

        self.progress_label = tk.Label(
            top_info_frame,
            text="",
            font=("맑은 고딕", 17),
            bg="#f2f2f2"
        )
        self.progress_label.pack(pady=(0, 6))

        self.try_label = tk.Label(
            top_info_frame,
            text="",
            font=("맑은 고딕", 13),
            fg="gray25",
            bg="#f2f2f2"
        )
        self.try_label.pack()

        self.question_outer = tk.Frame(
            self.main_frame,
            bg="white",
            highlightbackground="black",
            highlightthickness=3,
            bd=0
        )
        self.question_outer.grid(row=3, column=0, sticky="nsew", padx=90, pady=(0, 20))
        self.question_outer.grid_rowconfigure(0, weight=1)
        self.question_outer.grid_columnconfigure(0, weight=1)

        self.question_box = tk.Message(
            self.question_outer,
            text="",
            font=("맑은 고딕", 24),
            bg="white",
            width=760,
            justify="center",
            padx=35,
            pady=35
        )
        self.question_box.grid(row=0, column=0, sticky="nsew")

        self.answer_frame = tk.Frame(self.main_frame, bg="#f2f2f2")
        self.answer_frame.grid(row=4, column=0, sticky="ew", pady=(0, 10))
        self.answer_frame.grid_columnconfigure(0, weight=1)
        self.answer_frame.grid_columnconfigure(1, weight=1)

        # 주관식 입력 영역
        self.short_answer_frame = tk.Frame(self.answer_frame, bg="#f2f2f2")
        self.short_answer_frame.grid(row=0, column=0, columnspan=2, sticky="ew")

        self.answer_entry = tk.Entry(
            self.short_answer_frame,
            font=("맑은 고딕", 18),
            justify="center"
        )
        self.answer_entry.grid(row=0, column=0, padx=220, sticky="ew", ipady=10)
        self.short_answer_frame.grid_columnconfigure(0, weight=1)
        self.answer_entry.bind("<Return>", lambda event: self.check_short_answer())

        self.submit_btn = tk.Button(
            self.short_answer_frame,
            text="정답 제출",
            font=("맑은 고딕", 14, "bold"),
            width=14,
            height=2,
            bg="white",
            command=self.check_short_answer
        )
        self.submit_btn.grid(row=1, column=0, pady=(14, 0))

        # 객관식 보기 영역
        self.choice_frame = tk.Frame(self.answer_frame, bg="#f2f2f2")
        self.choice_buttons = []
        for idx in range(4):
            btn = tk.Button(
                self.choice_frame,
                text="",
                font=("맑은 고딕", 14, "bold"),
                width=28,
                height=3,
                bg="white",
                wraplength=420,
                justify="left"
            )
            btn.grid(row=idx // 2, column=idx % 2, padx=12, pady=8, sticky="ew")
            self.choice_buttons.append(btn)
        self.choice_frame.grid_columnconfigure(0, weight=1)
        self.choice_frame.grid_columnconfigure(1, weight=1)

        self.feedback_label = tk.Label(
            self.main_frame,
            text="",
            font=("맑은 고딕", 14, "bold"),
            bg="#f2f2f2"
        )
        self.feedback_label.grid(row=5, column=0, pady=(4, 14))

        button_frame = tk.Frame(self.main_frame, bg="#f2f2f2")
        button_frame.grid(row=6, column=0, pady=(0, 10))

        exclude_btn = tk.Button(
            button_frame,
            text="이 문제 제외하기",
            font=("맑은 고딕", 14, "bold"),
            width=14,
            height=2,
            bg="white",
            command=self.exclude_current_question
        )
        exclude_btn.grid(row=0, column=0, padx=8, pady=6)

        stop_btn = tk.Button(
            button_frame,
            text="중간 종료",
            font=("맑은 고딕", 14, "bold"),
            width=14,
            height=2,
            bg="white",
            command=self.stop_and_show_result
        )
        stop_btn.grid(row=0, column=1, padx=8, pady=6)

        menu_btn = tk.Button(
            button_frame,
            text="과목 선택으로",
            font=("맑은 고딕", 14, "bold"),
            width=14,
            height=2,
            bg="white",
            command=self.confirm_go_main
        )
        menu_btn.grid(row=0, column=2, padx=8, pady=6)

    def show_next_question(self):
        if not self.current_questions:
            self.session_finished_early = False
            self.session_status_text = "학습 완료"
            self.build_result_screen()
            return

        self.current_question = self.current_questions.pop(0)
        self.current_question_number += 1
        self.current_wrong_count = 0
        self.current_shuffled_choices = []

        question_text = self.current_question["question"]

        self.subject_label.config(text=f"[ {self.current_subject} ]")
        self.progress_label.config(
            text=f"진행도: {self.current_question_number} / {self.total_questions}"
        )
        self.try_label.config(text="오답 횟수: 0 / 3")
        self.question_box.config(text=question_text)
        self.feedback_label.config(text="", fg="black")

        self.root.update_idletasks()
        outer_width = max(self.question_outer.winfo_width() - 100, 500)
        self.question_box.config(width=outer_width)

        if self.is_multiple_choice(self.current_question):
            self.show_multiple_choice_mode()
        else:
            self.show_short_answer_mode()

    def show_short_answer_mode(self):
        self.choice_frame.grid_forget()
        self.short_answer_frame.grid(row=0, column=0, columnspan=2, sticky="ew")

        self.answer_entry.config(state="normal")
        self.answer_entry.delete(0, tk.END)
        self.submit_btn.config(state="normal")
        self.answer_entry.focus()

    def show_multiple_choice_mode(self):
        self.short_answer_frame.grid_forget()
        self.choice_frame.grid(row=0, column=0, columnspan=2, sticky="nsew")

        choices = list(self.current_question.get("choices", []))
        random.shuffle(choices)
        self.current_shuffled_choices = choices

        for btn in self.choice_buttons:
            btn.grid_remove()

        for idx, option in enumerate(choices):
            btn = self.choice_buttons[idx]
            btn.grid()
            btn.config(
                text=option,
                state="normal",
                bg="white",
                command=lambda opt=option, button=btn: self.select_choice(opt, button)
            )

        for idx in range(len(choices), len(self.choice_buttons)):
            self.choice_buttons[idx].grid_remove()

    def check_short_answer(self):
        if not self.current_question or self.is_multiple_choice(self.current_question):
            return

        user_answer = self.answer_entry.get().strip()

        if not user_answer:
            messagebox.showwarning("입력 필요", "정답을 입력하세요.")
            return

        correct_answer = self.current_question["answer"]

        if self.normalize_text(user_answer) == self.normalize_text(correct_answer):
            self.correct_count += 1
            self.result_history.append({
                "question": self.current_question["question"],
                "user_answer": user_answer,
                "correct_answer": correct_answer,
                "result": "정답"
            })

            self.feedback_label.config(
                text="정답입니다! 잠시 후 다음 문제로 넘어갑니다.",
                fg="green"
            )
            self.answer_entry.config(state="disabled")
            self.submit_btn.config(state="disabled")
            self.root.after(900, self.move_to_next_question)
        else:
            self.current_wrong_count += 1
            self.try_label.config(text=f"오답 횟수: {self.current_wrong_count} / 3")

            if self.current_wrong_count >= 3:
                self.revealed_count += 1
                self.result_history.append({
                    "question": self.current_question["question"],
                    "user_answer": user_answer,
                    "correct_answer": correct_answer,
                    "result": "3회 오답 후 정답 공개"
                })

                self.feedback_label.config(
                    text=f"3번 틀렸습니다. 정답: {correct_answer}",
                    fg="red"
                )
                self.answer_entry.config(state="disabled")
                self.submit_btn.config(state="disabled")
                self.root.after(1500, self.move_to_next_question)
            else:
                remain = 3 - self.current_wrong_count
                self.feedback_label.config(
                    text=f"오답입니다. 다시 입력하세요. 남은 기회: {remain}",
                    fg="red"
                )
                self.answer_entry.delete(0, tk.END)
                self.answer_entry.focus()

    def select_choice(self, selected_answer, button):
        if not self.current_question or not self.is_multiple_choice(self.current_question):
            return

        correct_answer = self.current_question["answer"]
        button.config(state="disabled", bg="#f8d7da")

        if self.normalize_text(selected_answer) == self.normalize_text(correct_answer):
            self.correct_count += 1
            self.result_history.append({
                "question": self.current_question["question"],
                "user_answer": selected_answer,
                "correct_answer": correct_answer,
                "result": "정답"
            })

            self.feedback_label.config(
                text="정답입니다! 잠시 후 다음 문제로 넘어갑니다.",
                fg="green"
            )
            self.disable_choice_buttons()
            button.config(bg="#d4edda")
            self.root.after(900, self.move_to_next_question)
            return

        self.current_wrong_count += 1
        self.try_label.config(text=f"오답 횟수: {self.current_wrong_count} / 3")

        if self.current_wrong_count >= 3:
            self.revealed_count += 1
            self.result_history.append({
                "question": self.current_question["question"],
                "user_answer": selected_answer,
                "correct_answer": correct_answer,
                "result": "3회 오답 후 정답 공개"
            })

            self.feedback_label.config(
                text=f"3번 틀렸습니다. 정답: {correct_answer}",
                fg="red"
            )
            self.disable_choice_buttons()
            for btn in self.choice_buttons:
                if self.normalize_text(btn.cget("text")) == self.normalize_text(correct_answer):
                    btn.config(bg="#d4edda")
            self.root.after(1500, self.move_to_next_question)
        else:
            remain = 3 - self.current_wrong_count
            self.feedback_label.config(
                text=f"오답입니다. 다른 보기을 선택하세요. 남은 기회: {remain}",
                fg="red"
            )

    def move_to_next_question(self):
        self.show_next_question()

    def exclude_current_question(self):
        if not self.current_question or not self.current_subject:
            return

        answer = messagebox.askyesno(
            "문제 제외",
            "이 문제를 제외 목록에 추가할까요?\n다음 시험부터 이 문제는 출제되지 않습니다."
        )
        if not answer:
            return

        subject_excluded = self.excluded_question_bank.setdefault(self.current_subject, [])

        current_key = question_key(self.current_question)
        excluded_keys = {question_key(q) for q in subject_excluded}

        if current_key not in excluded_keys:
            subject_excluded.append(self.current_question)
            self.save_excluded_questions()

        self.feedback_label.config(
            text="이 문제가 제외되었습니다. 다음 문제로 넘어갑니다.",
            fg="blue"
        )
        self.disable_current_input()

        self.total_questions -= 1
        self.current_question_number -= 1

        if self.total_questions < 0:
            self.total_questions = 0
        if self.current_question_number < 0:
            self.current_question_number = 0

        self.root.after(700, self.move_to_next_question)

    def stop_and_show_result(self):
        answer = messagebox.askyesno(
            "중간 종료",
            "지금까지 푼 문제만 기준으로 결과 화면으로 이동할까요?"
        )
        if not answer:
            return

        self.session_finished_early = True
        self.session_status_text = "중간 종료"
        self.build_result_screen()

    def build_result_screen(self):
        self.clear_screen()

        solved_count = self.get_solved_count()
        unsolved_count = self.total_questions - solved_count

        result_frame = tk.Frame(self.root, bg="#f2f2f2")
        result_frame.pack(expand=True, fill="both", padx=30, pady=25)
        result_frame.grid_rowconfigure(3, weight=1)
        result_frame.grid_columnconfigure(0, weight=1)

        title = tk.Label(
            result_frame,
            text=f"{self.current_subject} 결과",
            font=("맑은 고딕", 28, "bold"),
            bg="#f2f2f2"
        )
        title.grid(row=0, column=0, pady=(5, 10))

        status_label = tk.Label(
            result_frame,
            text=self.session_status_text,
            font=("맑은 고딕", 15, "bold"),
            fg="blue" if self.session_finished_early else "green",
            bg="#f2f2f2"
        )
        status_label.grid(row=1, column=0, pady=(0, 12))

        summary = tk.Label(
            result_frame,
            text=(
                f"전체 문제 수: {self.total_questions}    "
                f"푼 문제 수: {solved_count}    "
                f"남은 문제 수: {unsolved_count}    "
                f"바로 맞춘 문제 수: {self.correct_count}    "
                f"3회 오답 후 정답 공개: {self.revealed_count}"
            ),
            font=("맑은 고딕", 14, "bold"),
            bg="#f2f2f2",
            wraplength=950,
            justify="center"
        )
        summary.grid(row=2, column=0, pady=(0, 18))

        list_outer = tk.Frame(
            result_frame,
            bg="white",
            highlightbackground="#999999",
            highlightthickness=1
        )
        list_outer.grid(row=3, column=0, sticky="nsew", pady=(0, 18))
        list_outer.grid_rowconfigure(0, weight=1)
        list_outer.grid_columnconfigure(0, weight=1)

        scrollbar = tk.Scrollbar(list_outer)
        scrollbar.grid(row=0, column=1, sticky="ns")

        self.result_text = tk.Text(
            list_outer,
            font=("맑은 고딕", 12),
            wrap="word",
            yscrollcommand=scrollbar.set,
            padx=15,
            pady=15,
            bg="white"
        )
        self.result_text.grid(row=0, column=0, sticky="nsew")
        scrollbar.config(command=self.result_text.yview)

        if not self.result_history:
            self.result_text.insert("end", "아직 푼 문제가 없습니다.\n")
        else:
            for idx, item in enumerate(self.result_history, start=1):
                self.result_text.insert("end", f"[푼 문제 {idx}]\n")
                self.result_text.insert("end", f"문제: {item['question']}\n")
                self.result_text.insert("end", f"입력/선택한 답: {item['user_answer']}\n")
                self.result_text.insert("end", f"정답: {item['correct_answer']}\n")
                self.result_text.insert("end", f"결과: {item['result']}\n")
                self.result_text.insert("end", "-" * 60 + "\n\n")

        self.result_text.config(state="disabled")

        button_frame = tk.Frame(result_frame, bg="#f2f2f2")
        button_frame.grid(row=4, column=0, pady=(0, 10))

        retry_btn = tk.Button(
            button_frame,
            text="다시하기",
            font=("맑은 고딕", 14, "bold"),
            width=14,
            height=2,
            bg="white",
            command=lambda: self.start_subject(self.current_subject)
        )
        retry_btn.grid(row=0, column=0, padx=12)

        menu_btn = tk.Button(
            button_frame,
            text="과목 선택",
            font=("맑은 고딕", 14, "bold"),
            width=14,
            height=2,
            bg="white",
            command=self.build_main_menu
        )
        menu_btn.grid(row=0, column=1, padx=12)

    def build_excluded_questions_screen(self):
        self.clear_screen()

        outer_frame = tk.Frame(self.root, bg="#f2f2f2")
        outer_frame.pack(expand=True, fill="both", padx=25, pady=20)
        outer_frame.grid_rowconfigure(2, weight=1)
        outer_frame.grid_columnconfigure(0, weight=1)

        title = tk.Label(
            outer_frame,
            text="제외한 문제 관리",
            font=("맑은 고딕", 28, "bold"),
            bg="#f2f2f2"
        )
        title.grid(row=0, column=0, pady=(10, 12))

        info = tk.Label(
            outer_frame,
            text="다시 포함을 누르면 다음 시험부터 해당 문제가 다시 출제됩니다.",
            font=("맑은 고딕", 13),
            bg="#f2f2f2"
        )
        info.grid(row=1, column=0, pady=(0, 15))

        list_container = tk.Frame(outer_frame, bg="#f2f2f2")
        list_container.grid(row=2, column=0, sticky="nsew")
        list_container.grid_rowconfigure(0, weight=1)
        list_container.grid_columnconfigure(0, weight=1)

        canvas = tk.Canvas(list_container, bg="#f2f2f2", highlightthickness=0)
        scrollbar = tk.Scrollbar(list_container, orient="vertical", command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg="#f2f2f2")

        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

        has_any = False

        for subject, questions in self.excluded_question_bank.items():
            if not questions:
                continue

            has_any = True

            subject_label = tk.Label(
                scrollable_frame,
                text=f"[{subject}]",
                font=("맑은 고딕", 18, "bold"),
                bg="#f2f2f2"
            )
            subject_label.pack(anchor="w", padx=10, pady=(15, 8))

            for item in questions:
                card = tk.Frame(
                    scrollable_frame,
                    bg="white",
                    highlightbackground="#bbbbbb",
                    highlightthickness=1
                )
                card.pack(fill="x", padx=10, pady=6)

                q_label = tk.Label(
                    card,
                    text=f"문제: {item['question']}",
                    font=("맑은 고딕", 12, "bold"),
                    bg="white",
                    anchor="w",
                    justify="left",
                    wraplength=850
                )
                q_label.pack(fill="x", padx=12, pady=(12, 6))

                a_label = tk.Label(
                    card,
                    text=f"정답: {item['answer']}",
                    font=("맑은 고딕", 11),
                    bg="white",
                    fg="gray25",
                    anchor="w",
                    justify="left",
                    wraplength=850
                )
                a_label.pack(fill="x", padx=12, pady=(0, 10))

                if self.is_multiple_choice(item):
                    choices_text = " / ".join(str(choice) for choice in item.get("choices", []))
                    c_label = tk.Label(
                        card,
                        text=f"보기: {choices_text}",
                        font=("맑은 고딕", 10),
                        bg="white",
                        fg="gray35",
                        anchor="w",
                        justify="left",
                        wraplength=850
                    )
                    c_label.pack(fill="x", padx=12, pady=(0, 10))

                btn = tk.Button(
                    card,
                    text="다시 포함",
                    font=("맑은 고딕", 11, "bold"),
                    width=12,
                    bg="white",
                    command=lambda s=subject, q=item: self.include_excluded_question(s, q)
                )
                btn.pack(anchor="e", padx=12, pady=(0, 12))

        if not has_any:
            empty_label = tk.Label(
                scrollable_frame,
                text="제외된 문제가 없습니다.",
                font=("맑은 고딕", 15),
                bg="#f2f2f2",
                fg="gray30"
            )
            empty_label.pack(pady=40)

        bottom_frame = tk.Frame(outer_frame, bg="#f2f2f2")
        bottom_frame.grid(row=3, column=0, pady=(18, 5))

        back_btn = tk.Button(
            bottom_frame,
            text="메인으로",
            font=("맑은 고딕", 14, "bold"),
            width=14,
            height=2,
            bg="white",
            command=self.build_main_menu
        )
        back_btn.grid(row=0, column=0, padx=12)

    def include_excluded_question(self, subject, item):
        subject_excluded = self.excluded_question_bank.get(subject, [])
        target_key = question_key(item)

        new_list = [q for q in subject_excluded if question_key(q) != target_key]

        if new_list:
            self.excluded_question_bank[subject] = new_list
        else:
            self.excluded_question_bank.pop(subject, None)

        self.save_excluded_questions()

        messagebox.showinfo("다시 포함", "다음 시험부터 이 문제가 다시 포함됩니다.")
        self.build_excluded_questions_screen()

    def confirm_go_main(self):
        answer = messagebox.askyesno(
            "과목 선택 이동",
            "현재 학습을 중단하고 과목 선택 화면으로 돌아가시겠습니까?"
        )
        if answer:
            self.build_main_menu()


if __name__ == "__main__":
    root = tk.Tk()
    app = CBTApp(root)
    root.mainloop()