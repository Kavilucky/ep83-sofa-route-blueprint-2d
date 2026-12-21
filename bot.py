#!/usr/bin/env python3
"""Демонстрационный Telegram polling: только один явно разрешенный чат."""
import json
import urllib.request
import uuid

HELP = (
    "Отправьте JSON плана в метрах (см. sample_plan.json): floor, obstacles, "
    "sofa.length, sofa.width, sofa.gap, start, goal; poses необязательны. "
    "По фото без замеров точный маршрут не рассчитывается."
)


class Telegram:
    def __init__(self, token):
        self.base="https://api.telegram.org/bot"+token+"/"

    def call(self, method, data):
        payload=json.dumps(data).encode("utf-8")
        req=urllib.request.Request(self.base+method,data=payload,
                                   headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req,timeout=20) as response:
            out=json.load(response)
        if not out.get("ok"):
            raise RuntimeError("Telegram API не принял запрос.")
        return out["result"]

    def document(self, chat, svg, caption):
        boundary="route-"+uuid.uuid4().hex
        parts=[]
        for key,value in [("chat_id",str(chat)),("caption",caption)]:
            parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n{value}\r\n".encode())
        parts.append((f"--{boundary}\r\nContent-Disposition: form-data; name=\"document\"; filename=\"route.svg\"\r\n"
                      "Content-Type: image/svg+xml\r\n\r\n").encode()+svg.encode("utf-8")+b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode())
        request=urllib.request.Request(self.base+"sendDocument",data=b"".join(parts),
                                       headers={"Content-Type":"multipart/form-data; boundary="+boundary})
        with urllib.request.urlopen(request,timeout=20) as response:
            result=json.load(response)
        if not result.get("ok"):
            raise RuntimeError("Telegram не принял чертеж.")


def dispatch(update, allowed, client, calculate):
    """Возвращает результат обработки. Не журналируем содержимое чужих чатов."""
    message=update.get("message") or {}
    chat=message.get("chat") or {}
    if chat.get("type")!="private" or str(chat.get("id"))!=str(allowed):
        return "ignored"
    chat_id=chat["id"]; text=message.get("text")
    if not isinstance(text,str) or text.startswith("/"):
        client.call("sendMessage",{"chat_id":chat_id,"text":HELP})
        return "help"
    try:
        if len(text)>12000:
            raise ValueError("Слишком большой запрос.")
        data=json.loads(text)
        result=calculate("tg-"+str(update["update_id"]),data)
    except (ValueError,KeyError,TypeError):
        client.call("sendMessage",{"chat_id":chat_id,"text":"НУЖЕН ЗАМЕР. Проверьте формат JSON. "+HELP})
        return "invalid"
    client.document(chat_id,result["svg"],result["status"]+"\n"+result["reason"])
    return "processed"
