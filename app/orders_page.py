# -*- coding: utf-8 -*-
from datetime import date
from PySide6.QtWidgets import (
    QLabel, QVBoxLayout, QHBoxLayout, QWidget,
    QPushButton, QDialog, QComboBox, QMessageBox
)
from styles import PAGE_TITLE_STYLE


class AddOrderDialog(QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("Добавить заказ")
        self.resize(350, 200)
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)

        # QComboBox для клиента
        layout.addWidget(QLabel("Клиент:"))
        self.client_combo = QComboBox()
        try:
            # Адаптировано под self.orders_repo / self.db
            conn = self.db.get_connection() if hasattr(self.db, "get_connection") else self.db.connection
            cursor = conn.cursor()
            cursor.execute("SELECT user_id, CONCAT_WS(' ', last_name, first_name) FROM users WHERE role_id = 3")
            for user in cursor.fetchall():
                self.client_combo.addItem(user[1], user[0])
            cursor.close()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка БД", f"Не удалось загрузить клиентов:\n{e}")
        layout.addWidget(self.client_combo)

        # QComboBox для статуса
        layout.addWidget(QLabel("Статус:"))
        self.status_combo = QComboBox()
        self.status_combo.addItems(["Новый", "В обработке", "Завершён"])
        self.status_combo.setCurrentIndex(0)
        layout.addWidget(self.status_combo)

        # Кнопки Сохранить и Отмена
        btn_layout = QHBoxLayout()
        self.save_btn = QPushButton("Сохранить")
        self.cancel_btn = QPushButton("Отмена")

        self.save_btn.clicked.connect(self.save_order)
        self.cancel_btn.clicked.connect(self.reject)

        btn_layout.addWidget(self.save_btn)
        btn_layout.addWidget(self.cancel_btn)
        layout.addLayout(btn_layout)

    def save_order(self):
        user_id = self.client_combo.currentData()
        status = self.status_combo.currentText()

        if user_id is None:
            QMessageBox.warning(self, "Внимание", "Выберите клиента!")
            return

        conn = self.db.get_connection() if hasattr(self.db, "get_connection") else self.db.connection
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO orders (order_date, user_id, status) VALUES (%s, %s, %s) RETURNING order_id",
                (date.today(), user_id, status)
            )
            order_id = cursor.fetchone()[0]
            conn.commit()
            QMessageBox.information(self, "Успех", f"Заказ №{order_id} добавлен!")
            self.accept()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить заказ:\n{e}")
        finally:
            cursor.close()


class OrdersPage(QWidget):
    def __init__(self, orders_repo=None):
        super().__init__()
        self.orders_repo = orders_repo
        self._setup_ui()

    def _setup_ui(self):
        orders_layout = QVBoxLayout(self)
        orders_layout.setContentsMargins(15, 15, 15, 15)

        # Верхняя панель: заголовок + кнопка «Добавить заказ»
        top_layout = QHBoxLayout()
        lbl_ord = QLabel("Список заказов")
        lbl_ord.setStyleSheet(PAGE_TITLE_STYLE)

        self.add_order_btn = QPushButton("Добавить заказ")
        self.add_order_btn.clicked.connect(self.open_add_order_dialog)

        top_layout.addWidget(lbl_ord)
        top_layout.addStretch()
        top_layout.addWidget(self.add_order_btn)

        orders_layout.addLayout(top_layout)
        orders_layout.addStretch()

    def open_add_order_dialog(self):
        # Передаём подключение к БД из orders_repo (или сам orders_repo)
        db_source = getattr(self.orders_repo, "db", self.orders_repo)
        dialog = AddOrderDialog(db_source, self)
        if dialog.exec():
            # Здесь позже можно вызвать метод обновления списка заказов
            pass
