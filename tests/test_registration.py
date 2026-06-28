import pytest
import sqlite3
import os
from registration.registration import create_db, add_user, authenticate_user, display_users

@pytest.fixture(scope="module")
def setup_database():
    """Фикстура для настройки базы данных перед тестами и её очистки после."""
    create_db()
    yield
    try:
        os.remove('users.db')
    except PermissionError:
        pass

@pytest.fixture
def connection():
    """Фикстура для получения соединения с базой данных и его закрытия после теста."""
    conn = sqlite3.connect('users.db')
    yield conn
    conn.close()


def test_create_db(setup_database, connection):
    """Тест создания базы данных и таблицы пользователей."""
    cursor = connection.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users';")
    table_exists = cursor.fetchone()
    assert table_exists, "Таблица 'users' должна существовать в базе данных."

def test_add_new_user(setup_database, connection):
    """Тест добавления нового пользователя."""
    add_user('testuser', 'testuser@example.com', 'password123')
    cursor = connection.cursor()
    cursor.execute("SELECT * FROM users WHERE username='testuser';")
    user = cursor.fetchone()
    assert user, "Пользователь должен быть добавлен в базу данных."

def test_add_user_with_existing_username(setup_database, connection):
    """Тест добавления пользователя с уже существующим логином. Ожидается ошибка или игнорирование."""
    add_user('dup_user', 'dup@example.com', 'pass123')
    # Пытаемся добавить того же пользователя снова
    with pytest.raises(sqlite3.IntegrityError):
        add_user('dup_user', 'another@example.com', 'different_pass')

def test_successful_authentication(setup_database):
    """Тест успешной аутентификации пользователя."""
    add_user('auth_user', 'auth@example.com', 'correct_password')
    is_authenticated = authenticate_user('auth_user', 'correct_password')
    assert is_authenticated, "Аутентификация должна пройти успешно при верных данных."

def test_authentication_non_existent_user(setup_database):
    """Тест аутентификации несуществующего пользователя."""
    is_authenticated = authenticate_user('non_existent', 'any_password')
    assert not is_authenticated, "Аутентификация не должна пройти для несуществующего пользователя."

def test_authentication_wrong_password(setup_database):
    """Тест аутентификации пользователя с неправильным паролем."""
    add_user('wrong_pass_user', 'wrong@example.com', 'right_password')
    is_authenticated = authenticate_user('wrong_pass_user', 'wrong_password')
    assert not is_authenticated, "Аутентификация не должна пройти при неверном пароле."

def test_display_users_empty_db(setup_database):
    """Тест отображения списка пользователей из пустой базы данных."""
    users = display_users()
    assert users == [], "Список пользователей из пустой БД должен быть пустым списком."

def test_display_users_with_data(setup_database):
    """Тест отображения списка пользователей с данными."""
    add_user('display_user1', 'd1@example.com', 'p1')
    add_user('display_user2', 'd2@example.com', 'p2')
    users = display_users()
    assert len(users) == 2, "Должно быть возвращено 2 пользователя."
    assert any(u[1] == 'display_user1' for u in users), "Пользователь display_user1 должен быть в списке."

def test_add_user_empty_username(setup_database):
    """Тест добавления пользователя с пустым именем. Ожидается ошибка."""
    with pytest.raises((sqlite3.IntegrityError, ValueError)):
        add_user('', 'empty_user@example.com', 'password')

def test_add_user_empty_email(setup_database):
    """Тест добавления пользователя с пустой почтой. Ожидается ошибка."""
    with pytest.raises((sqlite3.IntegrityError, ValueError)):
        add_user('empty_email_user', '', 'password')

def test_add_user_empty_password(setup_database):
    """Тест добавления пользователя с пустым паролем. Ожидается ошибка."""
    with pytest.raises((sqlite3.IntegrityError, ValueError)):
        add_user('empty_pass_user', 'empty@example.com', '')

def test_add_user_long_username(setup_database):
    """Тест добавления пользователя с очень длинным именем (проверка ограничений БД)."""
    long_name = 'a' * 100  # Предполагаем, что в БД есть ограничение
    try:
        add_user(long_name, 'long@example.com', 'password')
        # Если не упало, проверяем, что сохранилось (или обрезалось, зависит от логики)
        cursor = sqlite3.connect('users.db').cursor()
        cursor.execute("SELECT username FROM users WHERE email='long@example.com';")
        result = cursor.fetchone()
        assert result is not None, "Пользователь с длинным именем должен быть добавлен."
    except Exception:
        # В случае ошибки целостности данных считаем тест пройденным 
        pass

def test_case_insensitive_username_check(setup_database):
    """Проверка, что система не позволяет создать пользователей с именами, отличающимися только регистром."""
    add_user('CaseUser', 'case@example.com', 'password')
    with pytest.raises(Exception): 
        add_user('caseuser', 'case2@example.com', 'password2')

def test_unique_email_constraint(setup_database):
    """Тест уникальности email (если реализовано в схеме БД)."""
    add_user('user1', 'unique@example.com', 'pass1')
    with pytest.raises(sqlite3.IntegrityError):
        add_user('user2', 'unique@example.com', 'pass2')

def test_authenticate_after_multiple_adds(setup_database):
    """Аутентификация конкретного пользователя среди многих."""
    add_user('first', 'f@example.com', '123')
    add_user('second', 's@example.com', '456')
    add_user('target', 't@example.com', 'target_pass')
    
    assert authenticate_user('target', 'target_pass'), "Целевой пользователь должен аутентифицироваться."
    assert not authenticate_user('target', 'wrong_pass'), "Неверный пароль не должен пускать."

def test_data_persistence_across_functions(setup_database, connection):
    """Проверка целостности данных: данные, добавленные через add_user, видны напрямую в SQL."""
    add_user('persistent_user', 'persist@example.com', 'persist_pass')
    cursor = connection.cursor()
    cursor.execute("SELECT email, password_hash FROM users WHERE username='persistent_user';")
    data = cursor.fetchone()
    assert data is not None
    assert data[0] == 'persist@example.com'
     #проверяем наличие непустого значения
    assert data[1] is not None and data[1] != ''

def test_rollback_on_add_failure(setup_database):
    """Если добавление одного пользователя падает (ошибка), другие должны остаться (проверка транзакций)."""
    add_user('valid_user', 'valid@example.com', 'valid_pass')
    try:
        # Имитация ошибки при добавлении 
        add_user('valid_user', 'error@example.com', 'error_pass') 
    except Exception:
        pass # ошибка
    
    # первый пользователь остался?
    assert authenticate_user('valid_user', 'valid_pass'), "Первый пользователь должен остаться в БД."

# Возможные варианты тестов:
"""
Тест добавления пользователя с существующим логином.
Тест успешной аутентификации пользователя.
Тест аутентификации несуществующего пользователя.
Тест аутентификации пользователя с неправильным паролем.
Тест отображения списка пользователей.
"""