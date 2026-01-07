import json
from enum import Enum

import requests
from flask import current_app

from config import Config

CODE_EVALUATION_URL = u'https://api.hackerearth.com/v4/partner/code-evaluation/submissions/'

from dataclasses import dataclass, field
from typing import Optional, Dict, Any


class RequestStatusCode(str, Enum):
    REQUEST_INITIATED = "REQUEST_INITIATED"
    REQUEST_QUEUED = "REQUEST_QUEUED"
    CODE_COMPILED = "CODE_COMPILED"
    REQUEST_COMPLETED = "REQUEST_COMPLETED"
    REQUEST_FAILED = "REQUEST_FAILED"


@dataclass
class RequestStatus:
    code: Optional[RequestStatusCode] = None
    message: Optional[str] = None

    @classmethod
    def from_dict(cls, d: Optional[Dict[str, Any]]):
        if not d:
            return cls()
        return cls(code=d.get("code"), message=d.get("message"))


@dataclass
class RunResult:
    status: Optional[str] = None
    status_detail: Optional[str] = None
    output: Optional[str] = None  # S3 filepath when present
    memory_used: Optional[int] = None  # in KB
    time_used: Optional[float] = None  # in ms

    @classmethod
    def from_dict(cls, d: Optional[Dict[str, Any]]):
        if not d:
            return cls()
        return cls(
            status=d.get("status"),
            status_detail=d.get("status_detail"),
            output=d.get("output"),
            memory_used=int(d.get("memory_used")) if d.get("memory_used") is not None else None,
            time_used=float(d.get("time_used")) * 1000 if d.get("time_used") is not None else None,
        )


@dataclass
class CompileResult:
    status: Optional[str] = None
    status_detail: Optional[str] = None

    @classmethod
    def from_dict(cls, d: Optional[Dict[str, Any]]):
        if not d:
            return cls(status=d if isinstance(d, str) else None)
        return cls(
            status=d.get("status") or d.get("status_detail") or d.get("compile_status"),
            status_detail=d.get("status_detail"),
        )


@dataclass
class Result:
    run: RunResult = field(default_factory=RunResult)
    compile: CompileResult = field(default_factory=CompileResult)

    @classmethod
    def from_dict(cls, d: Optional[Dict[str, Any]]):
        if not d:
            return cls()

        run_dict = d.get("run_status") or {}
        compile_dict = d.get("compile_status") or {}

        if isinstance(compile_dict, str):
            compile_dict = {"status": compile_dict}
        return cls(run=RunResult.from_dict(run_dict), compile=CompileResult.from_dict(compile_dict))


@dataclass
class CodeEvaluationResponse:
    # It is a UUID4 string which uniquely identifies each request made by the client.
    # It is used in the get status API call to get the status of the code evaluation request identified by this value.
    he_id: Optional[str] = None

    # It’s the context sent by the client while making the code evaluation request.
    context: Optional[str] = None

    # You can make a GET request to this URL to get the current status of your code evaluation request.
    status_update_url: Optional[str] = None

    # It represents the current status of the request.
    request_status: RequestStatus = field(default_factory=RequestStatus)

    #  It contains the compilation and execution results of the code evaluation request
    result: Result = field(default_factory=Result)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]):
        if not isinstance(d, dict):
            raise ValueError("expected dict")
        return cls(
            he_id=d.get("he_id"),
            context=d.get("context"),
            status_update_url=d.get("status_update_url"),
            request_status=RequestStatus.from_dict(d.get("request_status")),
            result=Result.from_dict(d.get("result"))
        )


def execute_code(code, basic_input, language, assignment_id, memory_limit_kb=246323, time_limit_sec=5):
    data = {
        'source': code,
        'lang': language,
        'time_limit': time_limit_sec,
        'memory_limit': memory_limit_kb,
        'input': basic_input,
        'context': str(assignment_id)
    }
    headers = {"client-secret": Config.HACKEREARTH_CLIENT_SECRET}

    resp = requests.post(CODE_EVALUATION_URL, json=data, headers=headers)

    jsonc = json.loads(resp.text)
    current_app.logger.info(f"Code execution response for assignment id {assignment_id}: {jsonc}")

    return CodeEvaluationResponse.from_dict(jsonc)


def get_status(he_id: str) -> CodeEvaluationResponse:
    url = f'https://api.hackerearth.com/v4/partner/code-evaluation/submissions/{he_id}/'
    headers = {"client-secret": Config.HACKEREARTH_CLIENT_SECRET}
    resp = requests.get(url, headers=headers)

    jsonc = json.loads(resp.text)
    current_app.logger.info(f"Code execution response for he_id {he_id}: {jsonc}")

    return CodeEvaluationResponse.from_dict(jsonc)


def download_output_from_s3(s3_filepath: str) -> str:
    if not s3_filepath or s3_filepath.strip() == "":
        return ""
    resp = requests.get(s3_filepath)
    return resp.text
