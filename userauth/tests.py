from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient, APIRequestFactory

from .serializers import RegisterModelSerializer
from .views import LoginAPIView

# URL names are defined in urls.py (name='register', 'login', 'logout'),
# so these work no matter what prefix the project's root urls.py uses.
REGISTER_URL = reverse('register')
LOGIN_URL = reverse('login')
LOGOUT_URL = reverse('logout')

# DRF returns 401 or 403 for unauthenticated requests depending on settings.
UNAUTHORIZED_CODES = (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN)


class RegisterModelSerializerTests(TestCase):
    def test_valid_data_creates_user(self):
        serializer = RegisterModelSerializer(
            data={'username': 'alice', 'password': 'StrongPass123'}
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        user = serializer.save()

        self.assertEqual(user.username, 'alice')
        self.assertTrue(User.objects.filter(username='alice').exists())

    def test_password_is_hashed(self):
        serializer = RegisterModelSerializer(
            data={'username': 'alice', 'password': 'StrongPass123'}
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        self.assertNotEqual(user.password, 'StrongPass123')
        self.assertTrue(user.check_password('StrongPass123'))

    def test_password_is_write_only(self):
        user = User.objects.create_user(username='alice', password='StrongPass123')
        data = RegisterModelSerializer(user).data

        self.assertIn('username', data)
        self.assertNotIn('password', data)

    def test_missing_password_is_invalid(self):
        serializer = RegisterModelSerializer(data={'username': 'alice'})
        self.assertFalse(serializer.is_valid())
        self.assertIn('password', serializer.errors)

    def test_missing_username_is_invalid(self):
        serializer = RegisterModelSerializer(data={'password': 'StrongPass123'})
        self.assertFalse(serializer.is_valid())
        self.assertIn('username', serializer.errors)

    def test_duplicate_username_is_invalid(self):
        User.objects.create_user(username='alice', password='x')
        serializer = RegisterModelSerializer(
            data={'username': 'alice', 'password': 'StrongPass123'}
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn('username', serializer.errors)


class RegistrationViewTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_register_success(self):
        response = self.client.post(
            REGISTER_URL, {'username': 'alice', 'password': 'StrongPass123'}
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['message'], 'User Created Successfully!')
        self.assertTrue(User.objects.filter(username='alice').exists())

    def test_register_does_not_leak_password(self):
        response = self.client.post(
            REGISTER_URL, {'username': 'alice', 'password': 'StrongPass123'}
        )
        self.assertNotIn('password', response.data)

    def test_register_stores_hashed_password(self):
        self.client.post(
            REGISTER_URL, {'username': 'alice', 'password': 'StrongPass123'}
        )
        user = User.objects.get(username='alice')
        self.assertNotEqual(user.password, 'StrongPass123')
        self.assertTrue(user.check_password('StrongPass123'))

    def test_register_duplicate_username(self):
        User.objects.create_user(username='alice', password='x')
        response = self.client.post(
            REGISTER_URL, {'username': 'alice', 'password': 'StrongPass123'}
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('username', response.data)
        self.assertEqual(User.objects.filter(username='alice').count(), 1)

    def test_register_missing_password(self):
        response = self.client.post(REGISTER_URL, {'username': 'alice'})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('password', response.data)
        self.assertFalse(User.objects.filter(username='alice').exists())

    def test_register_missing_username(self):
        response = self.client.post(REGISTER_URL, {'password': 'StrongPass123'})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('username', response.data)

    def test_register_empty_body(self):
        response = self.client.post(REGISTER_URL, {})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_register_does_not_require_authentication(self):
        # No credentials set on the client: registration must still work.
        response = self.client.post(
            REGISTER_URL, {'username': 'bob', 'password': 'StrongPass123'}
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_register_get_not_allowed(self):
        response = self.client.get(REGISTER_URL)
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)


class LoginViewTests(TestCase):
    """Tests the routed login endpoint (DRF's obtain_auth_token)."""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='alice', password='StrongPass123'
        )

    def test_login_success_returns_token(self):
        response = self.client.post(
            LOGIN_URL, {'username': 'alice', 'password': 'StrongPass123'}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('token', response.data)
        self.assertEqual(
            response.data['token'], Token.objects.get(user=self.user).key
        )

    def test_login_twice_returns_same_token(self):
        creds = {'username': 'alice', 'password': 'StrongPass123'}
        first = self.client.post(LOGIN_URL, creds)
        second = self.client.post(LOGIN_URL, creds)

        self.assertEqual(first.data['token'], second.data['token'])
        self.assertEqual(Token.objects.filter(user=self.user).count(), 1)

    def test_login_wrong_password(self):
        response = self.client.post(
            LOGIN_URL, {'username': 'alice', 'password': 'wrong'}
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertNotIn('token', response.data)

    def test_login_unknown_user(self):
        response = self.client.post(
            LOGIN_URL, {'username': 'nobody', 'password': 'whatever'}
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertNotIn('token', response.data)

    def test_login_missing_fields(self):
        response = self.client.post(LOGIN_URL, {})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_inactive_user_rejected(self):
        self.user.is_active = False
        self.user.save()

        response = self.client.post(
            LOGIN_URL, {'username': 'alice', 'password': 'StrongPass123'}
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_after_register(self):
        self.client.post(
            REGISTER_URL, {'username': 'bob', 'password': 'StrongPass123'}
        )
        response = self.client.post(
            LOGIN_URL, {'username': 'bob', 'password': 'StrongPass123'}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('token', response.data)


class LoginAPIViewTests(TestCase):
    """
    LoginAPIView is defined in views.py but not routed in urls.py
    (the URL uses obtain_auth_token instead), so it is tested directly.
    """

    def setUp(self):
        self.factory = APIRequestFactory()
        self.view = LoginAPIView.as_view()
        self.user = User.objects.create_user(
            username='alice', password='StrongPass123'
        )

    def _post(self, data):
        request = self.factory.post('/login/', data, format='json')
        return self.view(request)

    def test_valid_credentials_return_token(self):
        response = self._post({'username': 'alice', 'password': 'StrongPass123'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data['token'], Token.objects.get(user=self.user).key
        )

    def test_invalid_credentials_return_401(self):
        response = self._post({'username': 'alice', 'password': 'wrong'})

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data['error'], 'Invalid Credentials!')

    def test_missing_credentials_return_401(self):
        response = self._post({})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_no_token_created_on_failure(self):
        self._post({'username': 'alice', 'password': 'wrong'})
        self.assertFalse(Token.objects.filter(user=self.user).exists())


class LogoutViewTests(TestCase):
    """
    These tests assume the project's settings.py has TokenAuthentication in
    REST_FRAMEWORK['DEFAULT_AUTHENTICATION_CLASSES'] and IsAuthenticated in
    DEFAULT_PERMISSION_CLASSES (the views' comments mention these "universal
    settings").
    """

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='alice', password='StrongPass123'
        )
        self.token = Token.objects.create(user=self.user)

    def test_logout_success(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')
        response = self.client.post(LOGOUT_URL)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['msg'], 'Logout Successful!')

    def test_logout_deletes_token(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')
        self.client.post(LOGOUT_URL)

        self.assertFalse(Token.objects.filter(key=self.token.key).exists())

    def test_logout_keeps_user(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')
        self.client.post(LOGOUT_URL)

        self.assertTrue(User.objects.filter(username='alice').exists())

    def test_token_unusable_after_logout(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')
        self.client.post(LOGOUT_URL)

        second = self.client.post(LOGOUT_URL)
        self.assertIn(second.status_code, UNAUTHORIZED_CODES)

    def test_logout_without_token_is_unauthorized(self):
        response = self.client.post(LOGOUT_URL)
        self.assertIn(response.status_code, UNAUTHORIZED_CODES)

    def test_logout_with_invalid_token_is_unauthorized(self):
        self.client.credentials(HTTP_AUTHORIZATION='Token not-a-real-token')
        response = self.client.post(LOGOUT_URL)
        self.assertIn(response.status_code, UNAUTHORIZED_CODES)

    def test_logout_only_deletes_own_token(self):
        other = User.objects.create_user(username='bob', password='StrongPass123')
        other_token = Token.objects.create(user=other)

        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')
        self.client.post(LOGOUT_URL)

        self.assertTrue(Token.objects.filter(key=other_token.key).exists())


class AuthFlowIntegrationTests(TestCase):
    def test_register_login_logout_flow(self):
        client = APIClient()
        creds = {'username': 'carol', 'password': 'StrongPass123'}

        register = client.post(REGISTER_URL, creds)
        self.assertEqual(register.status_code, status.HTTP_201_CREATED)

        login = client.post(LOGIN_URL, creds)
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        token = login.data['token']

        client.credentials(HTTP_AUTHORIZATION=f'Token {token}')
        logout = client.post(LOGOUT_URL)
        self.assertEqual(logout.status_code, status.HTTP_200_OK)

        # Token is now dead.
        again = client.post(LOGOUT_URL)
        self.assertIn(again.status_code, UNAUTHORIZED_CODES)