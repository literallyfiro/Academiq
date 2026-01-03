import enum
import time
from typing import Dict, Any

from bson import ObjectId
from mongoengine import *

import code_runner


class ValidationResult(EmbeddedDocument):
    does_compile = BooleanField(required=True)
    is_correct = BooleanField(required=True)
    max_memory_kb = IntField()
    max_time_ms = FloatField()
    stdout = StringField()
    memory_limit_exceeded = BooleanField(default=False)
    time_limit_exceeded = BooleanField(default=False)
    err_sig = StringField()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "does_compile": self.does_compile,
            "is_correct": self.is_correct,
            "max_memory_kb": self.max_memory_kb,
            "max_time_ms": self.max_time_ms,
            "stdout": self.stdout,
            "memory_limit_exceeded": self.memory_limit_exceeded,
            "time_limit_exceeded": self.time_limit_exceeded,
            "err_sig": self.err_sig,
        }


# Language	Lang Argument
class Language(str, enum.Enum):
    C = "C"
    CPP14 = "CPP14"
    CPP17 = "CPP17"
    CLOJURE = "CLOJURE"
    CSHARP = "CSHARP"
    GO = "GO"
    HASKELL = "HASKELL"
    JAVA8 = "JAVA8"
    JAVA14 = "JAVA14"
    JAVASCRIPT_NODE = "JAVASCRIPT_NODE"
    KOTLIN = "KOTLIN"
    OBJECTIVEC = "OBJECTIVEC"
    PASCAL = "PASCAL"
    PERL = "PERL"
    PHP = "PHP"
    PYTHON = "PYTHON"
    PYTHON3 = "PYTHON3"
    PYTHON3_8 = "PYTHON3_8"
    R = "R"
    RUBY = "RUBY"
    RUST = "RUST"
    SCALA = "SCALA"
    SWIFT = "SWIFT"
    TYPESCRIPT = "TYPESCRIPT"

    @property
    def highlight_alias(self):
        """Maps Enum values to highlight.js language classes."""
        val = self.value.upper()

        if val.startswith("PYTHON"): return "python"
        if val.startswith("CPP") or val == "C": return "cpp"
        if val.startswith("JAVA"): return "java"
        if val.startswith("JAVASCRIPT"): return "javascript"

        mapping = {
            "CSHARP": "csharp",
            "GO": "go",
            "RUST": "rust",
            "SWIFT": "swift",
            "TYPESCRIPT": "typescript",
            "RUBY": "ruby",
            "PHP": "php",
            "HASKELL": "haskell",
            "SCALA": "scala",
            "CLOJURE": "clojure",
            "PASCAL": "pascal",
            "KOTLIN": "kotlin",
            "OBJECTIVEC": "objectivec"
        }

        return mapping.get(val, "plaintext")


class Question(EmbeddedDocument):
    id = ObjectIdField(required=True, default=ObjectId)
    text = StringField()
    starter_code = StringField()
    expected_output = StringField()
    time_limit_ms = IntField(default=2000, min_value=80, max_value=19999)
    memory_limit_mb = IntField(default=200, min_value=10, max_value=4096)
    language = EnumField(Language, required=True, default=Language.PYTHON3)

    # def validate_answer(self, code_submitted: str, attempt_id: str) -> ValidationResult:
    #     if not code_submitted or code_submitted.strip() == "":
    #         return ValidationResult(
    #             does_compile=False,
    #             is_correct=False,
    #             max_memory_kb=0,
    #             max_time_ms=0,
    #             stdout="",
    #             memory_limit_exceeded=False,
    #             time_limit_exceeded=False
    #         )
    #
    #     result = code_runner.execute_code(
    #         code=code_submitted,
    #         basic_input="",
    #         language=self.language.value,
    #         attempt_id=attempt_id,
    #         memory_limit_kb=self.memory_limit_mb * 1024,
    #         time_limit_sec=200,
    #     )
    #
    #     he_id = result.he_id
    #
    #     time.sleep(5) # wait for code to be processed
    #
    #     status_result = code_runner.get_status(he_id)
    #
    #     does_compile = status_result.result.compile.status == "OK"
    #     is_correct = False
    #     if does_compile:
    #         is_correct = True
    #     memory_limit_exceeded = status_result.result.run.status == "MLE"
    #     time_limit_exceeded = status_result.result.run.status == "TLE"
    #     err_sig = status_result.result.run.status_detail if status_result.result.run.status == "RE" else None
    #
    #     if err_sig or memory_limit_exceeded or time_limit_exceeded:
    #         is_correct = False
    #
    #     output_s3 = status_result.result.run.output
    #     stdout = code_runner.download_output_from_s3(output_s3)
    #
    #     if self.expected_output:
    #         if stdout.strip() != self.expected_output.strip():
    #             is_correct = False
    #
    #     max_memory_kb = status_result.result.run.memory_used
    #     if max_memory_kb is not None and max_memory_kb > self.memory_limit_mb * 1024:
    #         memory_limit_exceeded = True
    #         is_correct = False
    #
    #     time_used_ms = status_result.result.run.time_used
    #     if time_used_ms is not None and time_used_ms > self.time_limit_ms:
    #         time_limit_exceeded = True
    #         is_correct = False
    #
    #     return ValidationResult(
    #         does_compile=does_compile,
    #         is_correct=is_correct,
    #         max_memory_kb=max_memory_kb,
    #         max_time_ms=time_used_ms,
    #         stdout=stdout,
    #         memory_limit_exceeded=memory_limit_exceeded,
    #         time_limit_exceeded=time_limit_exceeded,
    #         err_sig=err_sig,
    #         expected_output=self.expected_output,
    #     )
    def validate_answer(self, code_submitted: str, attempt_id: str) -> ValidationResult:
        # Handle empty submission
        if not code_submitted or code_submitted.strip() == "":
            return ValidationResult(
                does_compile=False,
                is_correct=False,
                max_memory_kb=0,
                max_time_ms=0,
                stdout="",
                memory_limit_exceeded=False,
                time_limit_exceeded=False
            )

        # Execute the code
        result = code_runner.execute_code(
            code=code_submitted,
            basic_input="",
            language=self.language.value,
            attempt_id=attempt_id,
            memory_limit_kb=self.memory_limit_mb * 1024,
            time_limit_sec=200,
        )

        # Wait for processing and get status
        time.sleep(5)
        status_result = code_runner.get_status(result.he_id)

        # Extract execution details
        run_result = status_result.result.run
        compile_result = status_result.result.compile

        does_compile = compile_result.status == "OK"
        if not does_compile:
            return ValidationResult(
                does_compile=False,
                is_correct=False,
                max_memory_kb=0,
                max_time_ms=0,
                stdout="",
                memory_limit_exceeded=False,
                time_limit_exceeded=False
            )

        # Get execution metrics
        max_memory_kb = run_result.memory_used or 0
        time_used_ms = run_result.time_used or 0
        stdout = code_runner.download_output_from_s3(run_result.output)

        # Check for runtime errors
        memory_limit_exceeded = run_result.status == "MLE" or max_memory_kb > self.memory_limit_mb * 1024
        time_limit_exceeded = run_result.status == "TLE" or time_used_ms > self.time_limit_ms
        err_sig = run_result.status_detail if run_result.status == "RE" else None

        # Determine correctness
        is_correct = True

        if err_sig or memory_limit_exceeded or time_limit_exceeded:
            is_correct = False
        elif self.expected_output:  # Only validate output if expected_output is defined
            if stdout.strip() != self.expected_output.strip():
                is_correct = False

        return ValidationResult(
            does_compile=does_compile,
            is_correct=is_correct,
            max_memory_kb=max_memory_kb,
            max_time_ms=time_used_ms,
            stdout=stdout,
            memory_limit_exceeded=memory_limit_exceeded,
            time_limit_exceeded=time_limit_exceeded,
            err_sig=err_sig
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": str(self.id),
            "text": self.text,
            "starter_code": self.starter_code,
            "expected_output": self.expected_output,
            "time_limit_ms": self.time_limit_ms,
            "memory_limit_mb": self.memory_limit_mb,
            "language": self.language.value,
            "available_languages": [lang.value for lang in Language]
        }
