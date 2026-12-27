"""Create a complete public developer profile for synthetic smoke scenarios."""


def publish_profile(api, fields):
    skills = api('GET', '/skills?limit=1')['items']
    if not skills:
        raise RuntimeError('프로필 검증에는 기술 기준데이터 적재가 필요합니다.')
    profile = {**fields, 'skills': [{'skillId': skills[0]['skillId']}]}
    saved = api('PUT', '/members/me/profile', {**profile, 'isPublic': False})
    experience = api('POST', '/members/me/experiences', {
        'title': '합성 메뉴·예약 프로젝트', 'roleName': '개발', 'summary': '메뉴 소개와 예약 API 구현',
        'ongoing': False, 'expectedVersion': saved['rowVersion'],
    })
    return api('PUT', '/members/me/profile', {**profile, 'expectedRowVersion': experience['profileRowVersion']})
