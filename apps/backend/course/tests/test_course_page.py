from django.test import override_settings
from rest_framework.test import APIClient

from course.models import Asset, Course, Enrollment, Group, Submission

from .base import PlatformCase
from .test_notebook_launch import HUB, SEED


def client_for(user):
    api = APIClient()
    api.force_authenticate(user)
    return api


class CourseDetailsTests(PlatformCase):
    def asset(self, name, content_type, **extra):
        fields = {"category": "course", "course": self.course, "status": "accepted", "owner": self.teacher,
                  "name": name, "object_key": f"accepted/{name}", "size": 10, "content_type": content_type}
        return Asset.objects.create(**{**fields, **extra})

    def test_details_round_trip_and_show_the_instructor(self):
        video = self.asset("intro.mp4", "video/mp4")
        cover = self.asset("cover.png", "image/png")
        r = client_for(self.teacher).patch(
            f"/api/v1/courses/{self.course.pk}/",
            {"summary": "Short", "learning_outcomes": "Plot data\nClean data", "duration_weeks": 4,
             "weekly_hours": "2-3 hours", "pace": "instructor_led", "intro_video": str(video.pk),
             "cover_image": str(cover.pk)},
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.content)
        data = self.api.get(f"/api/v1/courses/{self.course.pk}/").json()
        self.assertEqual(data["instructor_name"], "Test Teacher")
        self.assertEqual((data["duration_weeks"], data["pace"]), (4, "instructor_led"))
        self.assertFalse(data["intro_watched"])
        self.assertEqual(data["work_mode"], "team")

    def test_intro_video_must_be_an_accepted_video_of_this_course(self):
        other = Course.objects.create(title="Other", instructor=self.teacher)
        teacher = client_for(self.teacher)
        for bad in (
            self.asset("x.png", "image/png"),
            self.asset("p.mp4", "video/mp4", status="pending"),
            self.asset("o.mp4", "video/mp4", course=other),
            self.asset("s.ipynb", "video/mp4", category="assessment"),
        ):
            r = teacher.patch(f"/api/v1/courses/{self.course.pk}/", {"intro_video": str(bad.pk)}, format="json")
            self.assertEqual(r.status_code, 400, bad.name)
        self.assertEqual(
            self.api.patch(f"/api/v1/courses/{self.course.pk}/", {"summary": "x"}, format="json").status_code, 403
        )


@override_settings(NOTEBOOK_LAUNCH_PRIVATE_KEY=SEED, NOTEBOOK_ALLOWED_HOSTS=["hub.example.invalid"])
class GuidedStartTests(PlatformCase):
    def setUp(self):
        super().setUp()
        self.course.lab_url = HUB
        self.course.intro_video = Asset.objects.create(
            category="course", course=self.course, status="accepted", owner=self.teacher, name="i.mp4",
            object_key="accepted/i.mp4", size=10, content_type="video/mp4",
        )
        self.course.save()
        Enrollment.objects.create(student=self.other, course=self.course)

    def status(self, user):
        return client_for(user).get(f"/api/v1/courses/{self.course.pk}/notebook/").json()["status"]

    def test_video_then_choice_then_lab(self):
        self.assertEqual(self.status(self.other), "intro")
        api = client_for(self.other)
        self.assertEqual(api.post(f"/api/v1/courses/{self.course.pk}/intro-watched/").status_code, 200)
        self.assertEqual(self.status(self.other), "choose")
        self.assertEqual(api.post(f"/api/v1/courses/{self.course.pk}/work-alone/").status_code, 200)
        self.assertEqual(self.status(self.other), "ready")
        self.assertEqual(self.status(self.teacher), "ready")  # staff skip the guided start

    def test_alone_is_a_closed_team_that_can_be_left_for_a_real_team(self):
        api = client_for(self.other)
        api.post(f"/api/v1/courses/{self.course.pk}/work-alone/")
        solo = Group.objects.get(course=self.course, members=self.other)
        self.assertTrue(solo.solo)
        r = self.api.post(f"/api/v1/groups/{solo.pk}/join/")  # nobody joins someone working alone
        self.assertEqual(r.status_code, 400)
        lobby = self.api.get(f"/api/v1/courses/{self.course.pk}/lobby/").json()
        self.assertEqual([p["id"] for p in lobby["solo"]], [self.other.pk])
        self.assertNotIn(solo.pk, [t["id"] for t in lobby["teams"]])
        self.assertEqual(api.post(f"/api/v1/groups/{self.group.pk}/join/").status_code, 200)
        self.assertFalse(Group.objects.filter(pk=solo.pk).exists())  # the one-person team is gone

    def test_after_an_accepted_submission_the_choice_is_fixed(self):
        Submission.objects.create(exercise=self.exercise, student=self.student, group=self.group, status="accepted")
        r = self.api.post(f"/api/v1/courses/{self.course.pk}/work-alone/")
        self.assertEqual(r.status_code, 400)
        self.assertIn("already submitted", str(r.content))


class CoverImageTests(CourseDetailsTests):
    def test_only_the_published_cover_is_visible_before_enrolling(self):
        from course.policies.access import sees_asset

        cover = self.asset("cover.png", "image/png")
        other = self.asset("slide.png", "image/png")
        self.course.cover_image = cover
        self.course.save()
        self.assertTrue(sees_asset(self.other, cover))  # not enrolled
        self.assertFalse(sees_asset(self.other, other))
        intro = self.asset("intro.mp4", "video/mp4")
        self.course.intro_video = intro
        self.course.save()
        self.assertTrue(sees_asset(self.other, intro))  # the intro video introduces the course too
        self.course.is_published = False
        self.course.save()
        self.assertFalse(sees_asset(self.other, cover))
