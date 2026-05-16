from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.urls import reverse
from .models import Location, Order, UserProfile


class AuthTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_register_page_loads(self):
        response = self.client.get(reverse('register'))
        self.assertEqual(response.status_code, 200)

    def test_login_page_loads(self):
        response = self.client.get(reverse('login'))
        self.assertEqual(response.status_code, 200)

    def test_register_creates_user(self):
        response = self.client.post(reverse('register'), {
            'username': 'testuser',
            'first_name': 'Test',
            'last_name': 'User',
            'email': 'test@test.com',
            'phone_number': '555-1234',
            'password1': 'TestPass@123',
            'password2': 'TestPass@123',
        })
        self.assertTrue(User.objects.filter(username='testuser').exists())
        profile = UserProfile.objects.get(user__username='testuser')
        self.assertEqual(profile.role, 'student')

    def test_login_redirects_correctly(self):
        User.objects.create_user('logintest', password='pass1234')
        response = self.client.post(reverse('login'), {
            'username': 'logintest',
            'password': 'pass1234'
        })
        self.assertRedirects(response, reverse('home'))


class OrderTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.student = User.objects.create_user('stu', password='pass1234')
        UserProfile.objects.create(user=self.student, role='student')
        self.location = Location.objects.create(
            name='Test Cafe', location_id='T1',
            small_box_stock=5, medium_box_stock=5, large_box_stock=5
        )
        self.client.login(username='stu', password='pass1234')

    def test_order_page_loads(self):
        response = self.client.get(reverse('order_place', args=[self.location.pk]))
        self.assertEqual(response.status_code, 200)

    def test_place_order_creates_order(self):
        response = self.client.post(reverse('order_place', args=[self.location.pk]), {
            'small_box_qty': 1,
            'medium_box_qty': 0,
            'large_box_qty': 0,
        })
        self.assertEqual(Order.objects.filter(user=self.student).count(), 1)

    def test_place_order_deducts_stock(self):
        self.client.post(reverse('order_place', args=[self.location.pk]), {
            'small_box_qty': 2,
            'medium_box_qty': 0,
            'large_box_qty': 0,
        })
        self.location.refresh_from_db()
        self.assertEqual(self.location.small_box_stock, 3)

    def test_cannot_place_two_active_orders(self):
        # Place first order
        self.client.post(reverse('order_place', args=[self.location.pk]), {
            'small_box_qty': 1, 'medium_box_qty': 0, 'large_box_qty': 0,
        })
        # Try to place second
        self.client.post(reverse('order_place', args=[self.location.pk]), {
            'small_box_qty': 1, 'medium_box_qty': 0, 'large_box_qty': 0,
        })
        self.assertEqual(Order.objects.filter(user=self.student).count(), 1)

    def test_order_max_2_boxes(self):
        response = self.client.post(reverse('order_place', args=[self.location.pk]), {
            'small_box_qty': 2,
            'medium_box_qty': 1,
            'large_box_qty': 0,
        })
        # Should not create order (total = 3 > 2)
        self.assertEqual(Order.objects.filter(user=self.student).count(), 0)


class AdminTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin = User.objects.create_user('adm', password='pass1234')
        UserProfile.objects.create(user=self.admin, role='admin')
        self.student = User.objects.create_user('stu2', password='pass1234')
        UserProfile.objects.create(user=self.student, role='student')
        self.location = Location.objects.create(
            name='Cafe', location_id='C1',
            small_box_stock=5, medium_box_stock=5, large_box_stock=5
        )
        self.order = Order.objects.create(
            user=self.student, location=self.location,
            small_box_qty=1, status='pending'
        )
        self.client.login(username='adm', password='pass1234')

    def test_admin_can_see_orders(self):
        response = self.client.get(reverse('admin_orders'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.order.collection_code)

    def test_admin_can_approve_order(self):
        self.client.post(reverse('approve_order', args=[self.order.pk]))
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'active')

    def test_student_cannot_access_admin(self):
        self.client.logout()
        self.client.login(username='stu2', password='pass1234')
        response = self.client.get(reverse('admin_home'))
        self.assertRedirects(response, reverse('student_home'))
