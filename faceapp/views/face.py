import io

from django.contrib.auth.decorators import login_required
from django.core.files.base import ContentFile
from django.views.decorators.http import require_http_methods

from ..models import FaceFeature, Person, RecognizeLog
from ..utils.face import RESULT_MESSAGES, analyze, match, validate_upload
from ..utils.response import fail, ok


@login_required
@require_http_methods(["POST"])
def face_register(request):
    person = Person.objects.filter(pk=request.POST.get("person_id")).first()
    if person is None:
        return fail("人员不存在")

    uploaded = request.FILES.get("image")
    error = validate_upload(uploaded)
    if error:
        return fail(error)

    raw = uploaded.read()
    analysis = analyze(io.BytesIO(raw))
    if analysis["result"] != "ok":
        return ok({"result": analysis["result"], "message": analysis["message"]})

    # 重新录入时覆盖旧特征，保证一人一份最新底库
    FaceFeature.objects.filter(person=person).delete()
    feature = FaceFeature(person=person, embedding=analysis["embedding"])
    feature.image.save(uploaded.name, ContentFile(raw), save=True)

    return ok(
        {
            "result": "ok",
            "message": f"{person.name} 的人脸录入成功",
            "face_id": feature.id,
        }
    )


@login_required
@require_http_methods(["POST"])
def face_delete(request, person_id):
    deleted, _ = FaceFeature.objects.filter(person_id=person_id).delete()
    if not deleted:
        return fail("该人员还没有录入人脸")
    return ok({"message": "已删除该人员的人脸特征"})


def _person_payload(person, result):
    """只有识别成功才返回人员信息，避免低相似度时暴露身份。"""
    if result != "success" or person is None:
        return None
    return {
        "id": person.id,
        "code": person.code,
        "name": person.name,
        "department": person.department,
    }


@login_required
@require_http_methods(["POST"])
def recognize(request):
    uploaded = request.FILES.get("image")
    error = validate_upload(uploaded)
    if error:
        return fail(error)

    raw = uploaded.read()
    analysis = analyze(io.BytesIO(raw))

    # ---------- 感知失败：无脸 / 多人 / 过小，也写记录 ----------
    if analysis["result"] != "ok":
        log = RecognizeLog(result=analysis["result"], operator=request.user)
        log.image.save("capture.jpg", ContentFile(raw), save=True)
        return ok(
            {
                "result": analysis["result"],
                "message": analysis["message"],
                "person": None,
                "distance": None,
                "similarity": None,
                "log_id": log.id,
                "capture_url": log.image.url,
            }
        )

    # ---------- 比对并判定 ----------
    matched = match(analysis["embedding"])
    distance = matched["distance"]

    log = RecognizeLog(
        result=matched["result"],
        person=matched["person"],
        distance=distance,
        operator=request.user,
    )
    log.image.save("capture.jpg", ContentFile(raw), save=True)

    return ok(
        {
            "result": matched["result"],
            "message": RESULT_MESSAGES[matched["result"]],
            "person": _person_payload(matched["person"], matched["result"]),
            "distance": round(distance, 4) if distance is not None else None,
            "similarity": round(max(0.0, 1 - distance) * 100, 1)
            if distance is not None
            else None,
            "log_id": log.id,
            "capture_url": log.image.url,
        }
    )
