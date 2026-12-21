#!/usr/bin/env python3
"""Локальный HTTP-сервис для n8n и PostgreSQL, без публичного API."""
import hmac
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from core import check
from bot import Telegram, dispatch

MAX_BODY=128*1024


def connect():
    import psycopg
    return psycopg.connect(autocommit=True, connect_timeout=5)


def stored_check(conn, request_id, data):
    from psycopg.types.json import Jsonb
    if not isinstance(request_id,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}",request_id):
        raise ValueError("Некорректный request_id.")
    row=conn.execute("SELECT input, result FROM route_checks WHERE request_id=%s",(request_id,)).fetchone()
    if row:
        if row[0]!=data:
            raise ValueError("request_id уже использован для другого запроса.")
        return row[1]
    result=check(data)
    conn.execute("INSERT INTO route_checks(request_id,input,result) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                 (request_id,Jsonb(data),Jsonb(result)))
    row=conn.execute("SELECT input,result FROM route_checks WHERE request_id=%s",(request_id,)).fetchone()
    if row[0]!=data:
        raise ValueError("request_id занят другим запросом.")
    return row[1]


def poll(conn, client, allowed):
    # Отдельная блокировка защищает курсор при повторном запуске n8n.
    if not conn.execute("SELECT pg_try_advisory_lock(8311)").fetchone()[0]:
        return {"status":"busy"}
    try:
        offset=conn.execute("SELECT next_offset FROM telegram_cursor WHERE id=1").fetchone()[0]
        updates=client.call("getUpdates",{"offset":offset,"limit":3,"timeout":0,"allowed_updates":["message"]})
        counts={}
        for update in updates:
            kind=dispatch(update,allowed,client,lambda rid,data:stored_check(conn,rid,data))
            counts[kind]=counts.get(kind,0)+1
            new=update["update_id"]+1
            conn.execute("UPDATE telegram_cursor SET next_offset=GREATEST(next_offset,%s) WHERE id=1",(new,))
        return {"status":"ok","counts":counts}
    finally:
        conn.execute("SELECT pg_advisory_unlock(8311)")


def tick():
    token=os.environ.get("TELEGRAM_BOT_TOKEN","")
    chat=os.environ.get("TELEGRAM_CHAT_ID","")
    if not token or not chat:
        return {"status":"telegram_disabled"}
    with connect() as conn:
        return poll(conn,Telegram(token),chat)


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        # Запросы могут содержать личный план. Не печатаем их в журнал.
        pass

    def reply(self,code,data):
        raw=json.dumps(data,ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        token=os.environ.get("ROUTE_API_TOKEN","")
        if not token or not hmac.compare_digest(self.headers.get("Authorization",""),"Bearer "+token):
            return self.reply(401,{"error":"unauthorized"})
        try:
            size=int(self.headers.get("Content-Length","0"))
            if size<0 or size>MAX_BODY:
                return self.reply(413,{"error":"body too large"})
            data=json.loads(self.rfile.read(size)) if size else {}
            if self.path=="/check":
                if not isinstance(data,dict):
                    raise ValueError("Ожидается объект с request_id и plan.")
                with connect() as conn:
                    result=stored_check(conn,data.get("request_id"),data.get("plan"))
                return self.reply(200,result)
            if self.path=="/tick":
                return self.reply(200,tick())
            return self.reply(404,{"error":"not found"})
        except (ValueError,TypeError,KeyError):
            return self.reply(400,{"error":"Некорректный запрос. Проверьте замеры и sample_plan.json."})
        except Exception as exc:
            # Не выводим адрес Telegram с токеном или полное тело запроса.
            print("Ошибка сервиса:",type(exc).__name__,file=sys.stderr)
            return self.reply(502,{"error":"Проверка не завершена. Повторите после диагностики сервиса."})


if __name__=="__main__":
    if not os.environ.get("ROUTE_API_TOKEN"):
        raise SystemExit("ROUTE_API_TOKEN отсутствует.")
    HTTPServer(("0.0.0.0",8080),Handler).serve_forever()
