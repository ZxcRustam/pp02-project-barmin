# -*- coding: utf-8 -*-
import os
import psycopg2
from datetime import date
from typing import Any
from PySide6.QtCore import Qt,QDate
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QListWidgetItem,
    QListWidget,
    QLineEdit,
    QDateEdit,
)

from app.catalog_page import CatalogPage
from app.orders_page import OrdersPage
from app.product_page import ProductPage
from config import ICON_PATH, LOGO_PATH, ROLE_NAMES, WINDOW_TITLES
from db.connection import Database
from db.orders_repo import OrdersRepo
from db.products_repo import ProductsRepo
from styles import (
    APP_STYLE,
    BUTTON_STYLE,
    HEADER_LOGO_FALLBACK_STYLE,
    HEADER_STYLE,
    HEADER_USER_STYLE,
)
from utils.messages import show_error, show_info, show_warning_confirm


from datetime import date
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QComboBox, QPushButton, QMessageBox
)

class AddOrderDialog(QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.current_order_id = None
        self.setWindowTitle("Добавить заказ")
        self.resize(450, 480)
        self.setup_ui()
        self.load_products("")  # загружаем начальный список товаров

    def setup_ui(self):
        layout = QVBoxLayout(self)

        # --- Блок создания заказа (из РТ 38) ---
        layout.addWidget(QLabel("Клиент:"))
        self.client_combo = QComboBox()
        if self.db:
            conn = self.db.get_connection() if hasattr(self.db, "get_connection") else self.db.connection
            cursor = None
            try:
                cursor = conn.cursor()
                cursor.execute("SELECT user_id, CONCAT_WS(' ', last_name, first_name) FROM users WHERE role_id = 3")
                for user in cursor.fetchall():
                    self.client_combo.addItem(user[1], user[0])
            except Exception as e:
                QMessageBox.critical(self, "Ошибка БД", f"Не удалось загрузить клиентов:\n{e}")
            finally:
                if cursor:
                    cursor.close()
                if hasattr(self.db, "release_connection") and conn:
                    self.db.release_connection(conn)
        layout.addWidget(self.client_combo)

        layout.addWidget(QLabel("Статус:"))
        self.status_combo = QComboBox()
        self.status_combo.addItems(["Новый", "В обработке", "Завершён"])
        self.status_combo.setCurrentIndex(0)
        layout.addWidget(self.status_combo)

        self.save_btn = QPushButton("Сохранить")
        self.save_btn.clicked.connect(self.save_order)
        layout.addWidget(self.save_btn)

        # --- ЗАДАНИЕ 1: Поиск товара ---
        layout.addWidget(QLabel("Поиск товара:"))
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Поиск...")
        self.search_input.textChanged.connect(self.load_products)
        layout.addWidget(self.search_input)

        self.products_list = QListWidget()
        self.products_list.itemClicked.connect(self.on_product_selected)
        layout.addWidget(self.products_list)

        # --- ЗАДАНИЕ 2: Выбор размера / выпуска (из таблицы sizes) ---
        layout.addWidget(QLabel("Выпуск (размер):"))
        self.size_combo = QComboBox()
        if self.db:
            conn = self.db.get_connection() if hasattr(self.db, "get_connection") else self.db.connection
            cursor = None
            try:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM sizes ORDER BY size_id")
                for row in cursor.fetchall():
                    self.size_combo.addItem(str(row[1]), row[0])

                for size_id, name in cursor.fetchall():
                    self.size_combo.addItem(name, size_id)
            except Exception as e:
                QMessageBox.critical(self, "Ошибка БД", f"Не удалось загрузить выпуски:\n{e}")
            finally:
                if cursor:
                    cursor.close()
                if hasattr(self.db, "release_connection") and conn:
                    self.db.release_connection(conn)
        self.size_combo.currentIndexChanged.connect(self.update_stock_limit)
        layout.addWidget(self.size_combo)

        # --- ЗАДАНИЕ 3: Выбор количества ---
        layout.addWidget(QLabel("Количество:"))
        self.quantity_spin = QSpinBox()
        self.quantity_spin.setMinimum(1)
        self.quantity_spin.setMaximum(10)  # временно, до выбора товара
        layout.addWidget(self.quantity_spin)

        # --- Кнопки добавления позиции и закрытия ---
        btn_layout = QHBoxLayout()
        self.add_item_btn = QPushButton("Добавить в заказ")
        self.cancel_btn = QPushButton("Отмена / Закрыть")

        self.add_item_btn.clicked.connect(self.add_item_to_order)
        self.cancel_btn.clicked.connect(self.accept)

        btn_layout.addWidget(self.add_item_btn)
        btn_layout.addWidget(self.cancel_btn)
        layout.addLayout(btn_layout)

    # ЗАДАНИЕ 1: Загрузка товаров по поиску ILIKE
    def load_products(self, text=""):
        self.products_list.clear()
        if not self.db:
            return
        conn = self.db.get_connection() if hasattr(self.db, "get_connection") else self.db.connection
        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT p.product_id, p.name, p.price, COALESCE(SUM(s.quantity), 0) AS total_stock
                FROM products p
                LEFT JOIN stock_items s ON p.product_id = s.product_id
                WHERE p.name ILIKE %s
                GROUP BY p.product_id, p.name, p.price
                ORDER BY p.name
            """, (f"%{text}%",))
            for product_id, name, price, stock in cursor.fetchall():
                item = QListWidgetItem(f"{name} — {float(price):.2f} ₽ (Остаток: {stock})")
                item.setData(Qt.ItemDataRole.UserRole, (product_id, float(price), int(stock)))
                self.products_list.addItem(item)
        except Exception as e:
            QMessageBox.critical(self, "Ошибка БД", f"Ошибка поиска товаров:\n{e}")
        finally:
            if cursor:
                cursor.close()
            if hasattr(self.db, "release_connection") and conn:
                self.db.release_connection(conn)

    # ЗАДАНИЕ 3: Обновление максимума QSpinBox при выборе товара или выпуска
    def on_product_selected(self, item):
        self.update_stock_limit()

    def update_stock_limit(self):
        current_item = self.products_list.currentItem()
        if not current_item:
            return
        product_id, price, total_stock = current_item.data(Qt.ItemDataRole.UserRole)
        size_id = self.size_combo.currentData()

        stock = total_stock
        if self.db and size_id is not None:
            conn = self.db.get_connection() if hasattr(self.db, "get_connection") else self.db.connection
            cursor = None
            try:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT COALESCE(SUM(quantity), 0) FROM stock_items WHERE product_id = %s AND size_id = %s",
                    (product_id, size_id)
                )
                row = cursor.fetchone()
                if row is not None:
                    stock = int(row[0])
            finally:
                if cursor:
                    cursor.close()
                if hasattr(self.db, "release_connection") and conn:
                    self.db.release_connection(conn)

        self.quantity_spin.setMinimum(1)
        self.quantity_spin.setMaximum(max(1, stock))

    def save_order(self):
        user_id = self.client_combo.currentData()
        status = self.status_combo.currentText()
        if user_id is None:
            QMessageBox.warning(self, "Внимание", "Выберите клиента!")
            return

        conn = self.db.get_connection() if hasattr(self.db, "get_connection") else self.db.connection
        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO orders (order_date, user_id, status) VALUES (%s, %s, %s) RETURNING order_id",
                (date.today(), user_id, status)
            )
            self.current_order_id = cursor.fetchone()[0]
            conn.commit()
            QMessageBox.information(self, "Успех", f"Заказ №{self.current_order_id} создан! Теперь добавьте товары.")
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить заказ:\n{e}")
        finally:
            if cursor:
                cursor.close()
            if hasattr(self.db, "release_connection") and conn:
                self.db.release_connection(conn)

    # ЗАДАНИЕ 4: Сохранение товара в order_items
    def add_item_to_order(self):
        if not self.current_order_id:
            QMessageBox.warning(self, "Внимание", "Сначала нажмите «Сохранить», чтобы создать заказ!")
            return

        current_item = self.products_list.currentItem()
        if not current_item:
            QMessageBox.warning(self, "Внимание", "Выберите товар из списка!")
            return

        product_id, price, _ = current_item.data(Qt.ItemDataRole.UserRole)
        size_id = self.size_combo.currentData()
        quantity = self.quantity_spin.value()

        conn = self.db.get_connection() if hasattr(self.db, "get_connection") else self.db.connection
        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO order_items (order_id, product_id, size_id, quantity, price) VALUES (%s, %s, %s, %s, %s)",
                (self.current_order_id, product_id, size_id, quantity, price)
            )
            conn.commit()
            QMessageBox.information(self, "Успех", "Товар добавлен в заказ!")
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", f"Не удалось добавить товар в заказ:\n{e}")
        finally:
            if cursor:
                cursor.close()
            if hasattr(self.db, "release_connection") and conn:
                self.db.release_connection(conn)

class EditOrderDialog(QDialog):
    def __init__(self, db, order_id, parent=None):
        super().__init__(parent)
        self.db = db
        self.order_id = order_id
        self.setWindowTitle("Редактировать заказ")
        self.resize(520, 460)
        self.setup_ui()
        self.load_order_data()
        self.load_order_details()
        self.load_total()

    def setup_ui(self):
        layout = QVBoxLayout(self)

        # --- ЗАДАНИЕ 1: Дата заказа + кнопка «Сохранить дату» ---
        layout.addWidget(QLabel("Дата заказа:"))
        date_layout = QHBoxLayout()
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")

        self.save_date_btn = QPushButton("Сохранить дату")
        self.save_date_btn.clicked.connect(self.save_date)

        date_layout.addWidget(self.date_edit)
        date_layout.addWidget(self.save_date_btn)
        layout.addLayout(date_layout)

        # --- Клиент и статус (из предыдущей РТ) ---
        layout.addWidget(QLabel("Клиент:"))
        self.client_combo = QComboBox()
        if self.db:
            conn = self.db.get_connection() if hasattr(self.db, "get_connection") else self.db.connection
            cursor = None
            try:
                cursor = conn.cursor()
                cursor.execute("SELECT user_id, CONCAT_WS(' ', last_name, first_name) FROM users WHERE role_id = 3")
                for user in cursor.fetchall():
                    self.client_combo.addItem(user[1], user[0])
            except Exception as e:
                QMessageBox.critical(self, "Ошибка БД", f"Не удалось загрузить клиентов:\n{e}")
            finally:
                if cursor:
                    cursor.close()
                if hasattr(self.db, "release_connection") and conn:
                    self.db.release_connection(conn)
        layout.addWidget(self.client_combo)

        layout.addWidget(QLabel("Статус:"))
        self.status_combo = QComboBox()
        self.status_combo.addItems(["Новый", "В обработке", "Завершён"])
        layout.addWidget(self.status_combo)

        # --- ЗАДАНИЕ 2: Таблица состава заказа и удаление позиции ---
        layout.addWidget(QLabel("Состав заказа:"))
        self.items_table = QTableWidget()
        self.items_table.setColumnCount(5)
        self.items_table.setHorizontalHeaderLabels(["Товар", "Кол-во", "Цена", "Сумма", "ID"])
        self.items_table.setColumnHidden(4, True)
        self.items_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.items_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.items_table)

        items_ctrl_layout = QHBoxLayout()
        self.remove_item_btn = QPushButton("Удалить позицию")
        self.remove_item_btn.clicked.connect(self.remove_item)
        items_ctrl_layout.addWidget(self.remove_item_btn)

        items_ctrl_layout.addStretch()

        self.total_label = QLabel("Итого: 0.00 ₽")
        self.total_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        items_ctrl_layout.addWidget(self.total_label)
        layout.addLayout(items_ctrl_layout)

        # --- Общие кнопки Сохранить и Отмена ---
        btn_layout = QHBoxLayout()
        self.save_btn = QPushButton("Сохранить всё")
        self.cancel_btn = QPushButton("Закрыть / Отмена")

        self.save_btn.clicked.connect(self.save_order)
        self.cancel_btn.clicked.connect(self.reject)

        btn_layout.addWidget(self.save_btn)
        btn_layout.addWidget(self.cancel_btn)
        layout.addLayout(btn_layout)

    def load_order_data(self):
        if not self.db or not self.order_id:
            return
        conn = self.db.get_connection() if hasattr(self.db, "get_connection") else self.db.connection
        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT order_date, user_id, status FROM orders WHERE order_id = %s",
                (self.order_id,)
            )
            order = cursor.fetchone()
            if order is None:
                QMessageBox.warning(self, "Ошибка", "Заказ не найден в базе данных!")
                self.reject()
                return

            order_date, user_id, status = order
            if order_date:
                self.date_edit.setDate(QDate(order_date.year, order_date.month, order_date.day))

            client_idx = self.client_combo.findData(user_id)
            if client_idx >= 0:
                self.client_combo.setCurrentIndex(client_idx)

            if status:
                status_idx = self.status_combo.findText(status)
                if status_idx >= 0:
                    self.status_combo.setCurrentIndex(status_idx)
        except Exception as e:
            QMessageBox.critical(self, "Ошибка БД", f"Не удалось загрузить данные заказа:\n{e}")
            self.reject()
        finally:
            if cursor:
                cursor.close()
            if hasattr(self.db, "release_connection") and conn:
                self.db.release_connection(conn)

    # ЗАДАНИЕ 1: Сохранение только даты (save_date)
    def save_date(self):
        new_date = self.date_edit.date().toPython()
        conn = self.db.get_connection() if hasattr(self.db, "get_connection") else self.db.connection
        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE orders SET order_date = %s WHERE order_id = %s",
                (new_date, self.order_id)
            )
            conn.commit()
            QMessageBox.information(self, "Успех", "Дата обновлена!")
            parent_win = self.parent()
            if parent_win is not None and hasattr(parent_win, "load_orders"):
                getattr(parent_win, "load_orders")()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", f"Не удалось обновить дату:\n{e}")
        finally:
            if cursor:
                cursor.close()
            if hasattr(self.db, "release_connection") and conn:
                self.db.release_connection(conn)

    # ЗАДАНИЕ 2: Загрузка состава заказа
    def load_order_details(self):
        if not self.db or not self.order_id:
            return
        conn = self.db.get_connection() if hasattr(self.db, "get_connection") else self.db.connection
        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT COALESCE(p.name, 'Товар удален'), oi.quantity, oi.price,
                       (oi.quantity * oi.price) AS total, oi.order_item_id
                FROM order_items oi
                LEFT JOIN products p ON oi.product_id = p.product_id
                WHERE oi.order_id = %s
            """, (self.order_id,))
            items = cursor.fetchall()
            self.items_table.setRowCount(len(items))
            for row, item_data in enumerate(items):
                name, qty, price, total, item_id = item_data
                self.items_table.setItem(row, 0, QTableWidgetItem(str(name)))
                self.items_table.setItem(row, 1, QTableWidgetItem(str(qty)))
                self.items_table.setItem(row, 2, QTableWidgetItem(f"{float(price):.2f} ₽"))
                self.items_table.setItem(row, 3, QTableWidgetItem(f"{float(total):.2f} ₽"))
                self.items_table.setItem(row, 4, QTableWidgetItem(str(item_id)))
        except Exception as e:
            QMessageBox.critical(self, "Ошибка БД", f"Не удалось загрузить состав:\n{e}")
        finally:
            if cursor:
                cursor.close()
            if hasattr(self.db, "release_connection") and conn:
                self.db.release_connection(conn)

    # ЗАДАНИЕ 2: Пересчёт суммы заказа
    def load_total(self):
        if not self.db or not self.order_id:
            return
        conn = self.db.get_connection() if hasattr(self.db, "get_connection") else self.db.connection
        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT COALESCE(SUM(quantity * price), 0) FROM order_items WHERE order_id = %s",
                (self.order_id,)
            )
            row_data = cursor.fetchone()
            total = row_data[0] if row_data is not None else 0
            self.total_label.setText(f"Итого: {float(total):.2f} ₽")
        finally:
            if cursor:
                cursor.close()
            if hasattr(self.db, "release_connection") and conn:
                self.db.release_connection(conn)

    # ЗАДАНИЕ 2: Удаление позиции из order_items (remove_item)
    def remove_item(self):
        row = self.items_table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Внимание", "Выберите позицию в таблице!")
            return

        id_item = self.items_table.item(row, 4)
        if id_item is None:
            return
        order_item_id = int(id_item.text())

        conn = self.db.get_connection() if hasattr(self.db, "get_connection") else self.db.connection
        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM order_items WHERE order_item_id = %s", (order_item_id,))
            conn.commit()
            QMessageBox.information(self, "Успех", "Позиция удалена!")

            self.load_order_details()
            self.load_total()

            parent_win = self.parent()
            if parent_win is not None and hasattr(parent_win, "load_orders"):
                getattr(parent_win, "load_orders")()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", f"Не удалось удалить позицию:\n{e}")
        finally:
            if cursor:
                cursor.close()
            if hasattr(self.db, "release_connection") and conn:
                self.db.release_connection(conn)

    def save_order(self):
        new_date = self.date_edit.date().toPython()
        user_id = self.client_combo.currentData()
        status = self.status_combo.currentText()

        conn = self.db.get_connection() if hasattr(self.db, "get_connection") else self.db.connection
        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE orders SET order_date = %s, user_id = %s, status = %s WHERE order_id = %s",
                (new_date, user_id, status, self.order_id)
            )
            conn.commit()
            QMessageBox.information(self, "Успех", "Заказ обновлён!")
            parent_win = self.parent()
            if parent_win is not None and hasattr(parent_win, "load_orders"):
                getattr(parent_win, "load_orders")()
            self.accept()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", f"Не удалось обновить заказ:\n{e}")
        finally:
            if cursor:
                cursor.close()
            if hasattr(self.db, "release_connection") and conn:
                self.db.release_connection(conn)

class MainWindow(QMainWindow):
    def __init__(self, role_id=None, full_name=None, user_id=None, db=None):
        super().__init__()
        self.role_id = role_id
        self.full_name = full_name
        self.user_id = user_id if user_id else 4

        self.db = db if db is not None else Database()
        self.products_repo = ProductsRepo(self.db)
        self.orders_repo = OrdersRepo(self.db)

        self.setWindowTitle(WINDOW_TITLES[0])
        self.resize(850, 650)

        if os.path.exists(ICON_PATH):
            self.setWindowIcon(QIcon(ICON_PATH))

        self.setStyleSheet(APP_STYLE)

        self.setup_ui()
        self.setup_role_interface()
        self.load_products()

    def setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(10)

        header_widget = QWidget()
        header_widget.setStyleSheet(HEADER_STYLE)
        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(15, 10, 15, 10)

        logo_label = QLabel()
        logo_pixmap = QPixmap(LOGO_PATH)
        if not logo_pixmap.isNull():
            logo_label.setPixmap(
                logo_pixmap.scaledToHeight(60, Qt.TransformationMode.SmoothTransformation)
            )
        else:
            logo_label.setText("🎙️ МИР ПОДКАСТОВ")
            logo_label.setStyleSheet(HEADER_LOGO_FALLBACK_STYLE)
        header_layout.addWidget(logo_label)
        header_layout.addStretch()

        text = f"ФИО: {self.full_name} ({ROLE_NAMES.get(self.role_id)})" if self.full_name else "Гость"
        self.name_label = QLabel(text)
        self.name_label.setStyleSheet(HEADER_USER_STYLE)
        header_layout.addWidget(self.name_label)

        self.logout_button = QPushButton("Выход")
        self.logout_button.setStyleSheet(BUTTON_STYLE)
        self.logout_button.clicked.connect(self.handle_logout_click)
        header_layout.addWidget(self.logout_button)
        main_layout.addWidget(header_widget)

        self.stacked_widget = QStackedWidget()
        self.catalog_page = CatalogPage(
            products_repo=self.products_repo,
            on_open_product=lambda: self.switch_page(1),
            on_open_orders=self.handle_manager_click,
            on_open_admin=self.show_admin_panel,
            on_buy_click=self.buy_podcast_mock,
        )
        self.product_page = ProductPage(orders_repo=self.orders_repo)
        self.orders_page = OrdersPage(orders_repo=self.orders_repo)

        self.role_stack = QStackedWidget()

        self.manager_page = QWidget()
        manager_layout = QVBoxLayout(self.manager_page)
        manager_layout.addWidget(QLabel("Страница Менеджера"))

        self.admin_page = QWidget()
        admin_layout = QVBoxLayout(self.admin_page)
        admin_layout.addWidget(QLabel("Страница Администратора"))
        self.edit_order_btn = QPushButton("Редактировать заказ")
        self.edit_order_btn.clicked.connect(self.open_edit_order_dialog)
        self.edit_order_btn.setStyleSheet(BUTTON_STYLE)
        admin_layout.addWidget(self.edit_order_btn)
        self.delete_order_btn = QPushButton("Удалить заказ")
        self.delete_order_btn.clicked.connect(self.delete_order)
        self.delete_order_btn.setStyleSheet(BUTTON_STYLE)
        admin_layout.addWidget(self.delete_order_btn)



        self.role_stack.addWidget(self.manager_page)
        self.role_stack.addWidget(self.admin_page)

        orders_layout = self.orders_page.layout()
        if orders_layout is not None:
            orders_layout.addWidget(self.role_stack)
        else:
            orders_layout = QVBoxLayout(self.orders_page)
            orders_layout.addWidget(self.role_stack)

        # --- Таблица заказов (Задание 1.1 и Задание 3.1) ---
        self.orders_table = QTableWidget()
        self.orders_table.setColumnCount(4)
        self.orders_table.setHorizontalHeaderLabels(["Дата", "ФИО клиента", "Сумма", "Статус"])
        self.orders_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.orders_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.orders_table.cellClicked.connect(self.on_order_click)
        orders_layout.addWidget(self.orders_table)
        # ---------------------------------------------------
        # --- Таблица состава заказа и Итого (РТ: Состав заказа) ---
        orders_layout.addWidget(QLabel("Состав заказа:"))

        self.order_details_table = QTableWidget()
        self.order_details_table.setColumnCount(5)
        self.order_details_table.setHorizontalHeaderLabels(["Товар", "Количество", "Цена", "Сумма", "ID"])
        self.order_details_table.setColumnHidden(4, True)
        self.order_details_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.order_details_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        orders_layout.addWidget(self.order_details_table)
        details_bottom_widget = QWidget()
        details_bottom_layout = QHBoxLayout(details_bottom_widget)
        details_bottom_layout.setContentsMargins(0, 0, 0, 0)

        self.delete_item_btn = QPushButton("Удалить позицию")
        self.delete_item_btn.setStyleSheet(BUTTON_STYLE)
        self.delete_item_btn.clicked.connect(self.delete_order_item)
        details_bottom_layout.addWidget(self.delete_item_btn)

        details_bottom_layout.addStretch()

        self.order_total_label = QLabel("Итого: 0 ₽")
        self.order_total_label.setStyleSheet("font-size: 15px; font-weight: bold; color: #1A237E;")
        details_bottom_layout.addWidget(self.order_total_label)

        orders_layout.addWidget(details_bottom_widget)

        # ------------------------------------------------------------


        self.stacked_widget.addWidget(self.catalog_page)
        self.stacked_widget.addWidget(self.product_page)
        self.stacked_widget.addWidget(self.orders_page)
        self.stacked_widget.setCurrentIndex(0)
        main_layout.addWidget(self.stacked_widget)

        # Таблица корзины
        self.cart_table = QTableWidget()
        self.cart_table.setColumnCount(5)
        self.cart_table.setHorizontalHeaderLabels(["Наименование", "Количество", "Цена", "Сумма", "ID"])
        self.cart_table.setColumnHidden(4, True)
        self.cart_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.cart_table.setMaximumHeight(160)
        main_layout.addWidget(self.cart_table)

        # Панель управления корзиной (обёрнута в QWidget, чтобы скрывать у Гостя)
        self.cart_controls_widget = QWidget()
        cart_controls_layout = QHBoxLayout(self.cart_controls_widget)
        cart_controls_layout.setContentsMargins(15, 0, 15, 0)

        qty_label = QLabel("Новое кол-во:")
        qty_label.setStyleSheet("font-size: 13px; font-weight: bold; color: #2C3E50;")
        cart_controls_layout.addWidget(qty_label)

        self.change_quantity_spin = QSpinBox()
        self.change_quantity_spin.setMinimum(1)
        self.change_quantity_spin.setMaximum(999)
        self.change_quantity_spin.setStyleSheet("padding: 4px; font-size: 13px;")
        cart_controls_layout.addWidget(self.change_quantity_spin)

        self.change_qty_btn = QPushButton("Изменить")
        self.change_qty_btn.setStyleSheet(BUTTON_STYLE)
        self.change_qty_btn.clicked.connect(self.change_quantity)
        cart_controls_layout.addWidget(self.change_qty_btn)

        self.remove_cart_btn = QPushButton("Удалить")
        self.remove_cart_btn.setStyleSheet(BUTTON_STYLE)
        self.remove_cart_btn.clicked.connect(self.remove_from_cart)
        cart_controls_layout.addWidget(self.remove_cart_btn)

        cart_controls_layout.addStretch()

        self.total_label = QLabel("Итого: 0 ₽")
        self.total_label.setStyleSheet("font-size: 15px; font-weight: bold; color: #1A237E;")
        cart_controls_layout.addWidget(self.total_label)

        self.confirm_order_btn = QPushButton("Подтвердить заказ")
        self.confirm_order_btn.setStyleSheet(BUTTON_STYLE)
        self.confirm_order_btn.clicked.connect(lambda: self.confirm_order(self.user_id))
        cart_controls_layout.addWidget(self.confirm_order_btn)

        main_layout.addWidget(self.cart_controls_widget)

        bottom_layout = QHBoxLayout()
        bottom_layout.setContentsMargins(15, 5, 15, 10)

        self.back_button = QPushButton("Назад")
        self.back_button.setStyleSheet(BUTTON_STYLE)
        self.back_button.clicked.connect(self.go_back)
        bottom_layout.addWidget(self.back_button)

        btn_page2 = QPushButton("Стр. 2 (Карточка)")
        btn_page2.setStyleSheet(BUTTON_STYLE)
        btn_page2.clicked.connect(lambda: self.switch_page(1))
        bottom_layout.addWidget(btn_page2)

        self.btn_page3 = QPushButton("Стр. 3 (Заказы)")
        self.btn_page3.setStyleSheet(BUTTON_STYLE)
        self.btn_page3.clicked.connect(lambda: self.switch_page(2))
        bottom_layout.addWidget(self.btn_page3)

        self.orders_button = QPushButton("Заказы")
        self.orders_button.setStyleSheet(BUTTON_STYLE)
        self.orders_button.clicked.connect(lambda: self.switch_page(2))
        bottom_layout.addWidget(self.orders_button)

        self.add_order_button = QPushButton("Добавить заказ")
        self.add_order_button.setStyleSheet(BUTTON_STYLE)
        self.add_order_button.clicked.connect(self.open_add_order_dialog)  
        bottom_layout.addWidget(self.add_order_button)


        self.edit_order_button = QPushButton("Редактировать заказ")
        self.edit_order_button.setStyleSheet(BUTTON_STYLE)
        self.edit_order_button.clicked.connect(self.open_edit_order_dialog)  # <-- вставь эту строку
        bottom_layout.addWidget(self.edit_order_button)

        bottom_layout.addStretch()
        main_layout.addLayout(bottom_layout)

        self.setWindowTitle(WINDOW_TITLES[0])

    # Добавление товара в корзину
    def add_to_cart(self, name, quantity, price, product_id):
        row = self.cart_table.rowCount()
        self.cart_table.insertRow(row)
        self.cart_table.setItem(row, 0, QTableWidgetItem(str(name)))
        self.cart_table.setItem(row, 1, QTableWidgetItem(str(quantity)))
        self.cart_table.setItem(row, 2, QTableWidgetItem(str(price)))
        self.cart_table.setItem(row, 3, QTableWidgetItem(str(quantity * price)))
        self.cart_table.setItem(row, 4, QTableWidgetItem(str(product_id)))  # скрытая
        self.update_total()

    # Изменение количества товара
    def change_quantity(self):
        row = self.cart_table.currentRow()
        if row >= 0:
            price_item = self.cart_table.item(row, 2)
            if price_item is not None:
                new_quantity = self.change_quantity_spin.value()
                price = float(price_item.text())
                self.cart_table.setItem(row, 1, QTableWidgetItem(str(new_quantity)))
                self.cart_table.setItem(row, 3, QTableWidgetItem(str(new_quantity * price)))
                self.update_total()

    # Удаление товара из корзины
    def remove_from_cart(self):
        row = self.cart_table.currentRow()
        if row >= 0:
            self.cart_table.removeRow(row)
            self.update_total()

    # Подсчёт «Итого» + сброс
    def update_total(self):
        if self.cart_table.rowCount() == 0:
            self.total_label.setText("Итого: 0 ₽")
            return

        total = 0.0
        for row in range(self.cart_table.rowCount()):
            item = self.cart_table.item(row, 3)
            if item is not None:
                total += float(item.text())
        self.total_label.setText(f"Итого: {int(total) if total.is_integer() else total} ₽")

    # Оформление заказа с проверкой остатков и обновлением stock_items
    def confirm_order(self, user_id):
        if self.cart_table.rowCount() == 0:
            QMessageBox.warning(self, "Внимание", "Корзина пуста!")
            return

        conn = self.db.get_connection()
        if conn is None:
            QMessageBox.critical(self, "Ошибка", "Не удалось получить соединение с БД")
            return

        try:
            cursor = conn.cursor()

            for row in range(self.cart_table.rowCount()):
                id_item = self.cart_table.item(row, 4)
                qty_item = self.cart_table.item(row, 1)
                if id_item is None or qty_item is None:
                    continue

                product_id = int(id_item.text())
                quantity = int(qty_item.text())

                cursor.execute(
                    "SELECT COALESCE(SUM(quantity), 0) FROM stock_items WHERE product_id = %s",
                    (product_id,)
                )
                stock_row = cursor.fetchone()
                stock = stock_row[0] if stock_row is not None else 0

                if stock < quantity:
                    QMessageBox.critical(self, "Ошибка", f"Недостаточно товара (ID {product_id}) на складе")
                    cursor.close()
                    return

            cursor.execute(
                "INSERT INTO orders (order_date, user_id, status) VALUES (%s, %s, %s) RETURNING order_id",
                (date.today(), user_id, "Новый")
            )
            row_data = cursor.fetchone()
            if row_data is None:
                raise Exception("Не удалось получить order_id")
            order_id = row_data[0]

            for row in range(self.cart_table.rowCount()):
                id_item = self.cart_table.item(row, 4)
                qty_item = self.cart_table.item(row, 1)
                price_item = self.cart_table.item(row, 2)

                if id_item is None or qty_item is None or price_item is None:
                    continue

                product_id = int(id_item.text())
                quantity = int(qty_item.text())
                price = float(price_item.text())

                cursor.execute(
                    "INSERT INTO order_items (order_id, product_id, quantity, price) VALUES (%s, %s, %s, %s)",
                    (order_id, product_id, quantity, price)
                )

                cursor.execute(
                    "UPDATE stock_items SET quantity = quantity - %s WHERE product_id = %s",
                    (quantity, product_id)
                )

                if cursor.rowcount == 0:
                    QMessageBox.warning(self, "Ошибка", f"Нет остатков для товара (ID {product_id})")
                    conn.rollback()
                    cursor.close()
                    return

            conn.commit()
            cursor.close()

            self.cart_table.setRowCount(0)
            self.update_total()
            self.refresh_catalog()
            QMessageBox.information(self, "Успех", f"Заказ №{order_id} успешно оформлен!")

        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", f"Ошибка при оформлении заказа: {e}")
        finally:
            self.db.release_connection(conn)

    def handle_manager_click(self):
        self.switch_page(2)
        self.show_manager_panel()

    def go_back(self):
        current_index = self.stacked_widget.currentIndex()
        if current_index > 0:
            self.switch_page(current_index - 1)

    def switch_page(self, index):
        self.stacked_widget.setCurrentIndex(index)
        self.setWindowTitle(WINDOW_TITLES.get(index, WINDOW_TITLES[0]))
        if index == 0:
            self.refresh_catalog()
        elif index == 2:
            self.load_orders()

    def refresh_catalog(self):
        self.catalog_page.load_products()

    def load_products(self):
        self.catalog_page.load_products()

    def load_orders(self):
        conn = self.db.get_connection()
        if conn is None:
            return
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT o.order_id, o.order_date,
                       CONCAT_WS(' ', u.last_name, u.first_name, u.middle_name) AS full_name,
                       COALESCE(SUM(oi.quantity * oi.price), 0) AS total,
                       o.status
                FROM orders o
                LEFT JOIN users u ON o.user_id = u.user_id
                LEFT JOIN order_items oi ON o.order_id = oi.order_id
                GROUP BY o.order_id, u.last_name, u.first_name, u.middle_name, o.status
                ORDER BY o.order_date DESC
            """)
            orders = cursor.fetchall()
            cursor.close()

            self.orders_table.setRowCount(len(orders))
            for row, order in enumerate(orders):
                order_id, order_date, full_name, total, status = order

                date_item = QTableWidgetItem(str(order_date))
                date_item.setData(Qt.ItemDataRole.UserRole, int(order_id))

                self.orders_table.setItem(row, 0, date_item)
                self.orders_table.setItem(row, 1, QTableWidgetItem(str(full_name or "Удалённый пользователь")))
                self.orders_table.setItem(row, 2, QTableWidgetItem(f"{float(total):.2f} ₽"))
                self.orders_table.setItem(row, 3, QTableWidgetItem(str(status or "Новый")))
        except Exception as e:
            QMessageBox.critical(self, "Ошибка БД", f"Не удалось загрузить заказы: {e}")
        finally:
            self.db.release_connection(conn)

    def on_order_click(self, row, column):
        item = self.orders_table.item(row, 0)
        if item is None:
            return
        order_id = item.data(Qt.ItemDataRole.UserRole)
        self.current_order_id = order_id
        self.load_order_details(order_id)
        self.load_total(order_id)

    def load_order_details(self, order_id):
        if not order_id:
            return

        conn = self.db.get_connection()
        if conn is None:
            return
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT COALESCE(p.name, 'Товар удален') AS name,
                       oi.quantity, oi.price, (oi.quantity * oi.price) AS total,
                       oi.order_item_id
                FROM order_items oi
                LEFT JOIN products p ON oi.product_id = p.product_id
                WHERE oi.order_id = %s
            """, (order_id,))
            items = cursor.fetchall()
            cursor.close()

            self.order_details_table.setRowCount(len(items))
            for row, item_data in enumerate(items):
                name, qty, price, total, item_id = item_data
                self.order_details_table.setItem(row, 0, QTableWidgetItem(str(name)))
                self.order_details_table.setItem(row, 1, QTableWidgetItem(str(qty)))
                self.order_details_table.setItem(row, 2, QTableWidgetItem(f"{float(price):.2f} ₽"))
                self.order_details_table.setItem(row, 3, QTableWidgetItem(f"{float(total):.2f} ₽"))
                self.order_details_table.setItem(row, 4, QTableWidgetItem(str(item_id)))
        except Exception as e:
            QMessageBox.critical(self, "Ошибка БД", f"Не удалось загрузить состав заказа: {e}")
        finally:
            self.db.release_connection(conn)

    def load_total(self, order_id):
        if not order_id:
            return

        conn = self.db.get_connection()
        if conn is None:
            return
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT COALESCE(SUM(quantity * price), 0) AS total
                FROM order_items
                WHERE order_id = %s
            """, (order_id,))
            row_data = cursor.fetchone()
            total = row_data[0] if row_data is not None else 0
            cursor.close()

            self.order_total_label.setText(f"Итого: {float(total):.2f} ₽")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка БД", f"Не удалось рассчитать сумму: {e}")
        finally:
            self.db.release_connection(conn)

    def delete_order_item(self):
        row = self.order_details_table.currentRow()
        order_id = getattr(self, "current_order_id", None)
        if row < 0 or not order_id:
            QMessageBox.warning(self, "Внимание", "Выберите позицию для удаления!")
            return

        id_item = self.order_details_table.item(row, 4)
        if id_item is None:
            return
        order_item_id = int(id_item.text())

        conn = self.db.get_connection()
        if conn is None:
            return
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM order_items WHERE order_item_id = %s", (order_item_id,))
            conn.commit()
            cursor.close()

            self.load_order_details(order_id)
            self.load_total(order_id)
            self.load_orders()
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка БД", f"Не удалось удалить позицию: {e}")
        finally:
            self.db.release_connection(conn)



    def setup_role_interface(self):
        self.catalog_page.apply_role_visibility(self.role_id)

        if self.role_id == 1:
            # Администратор — показать все кнопки
            self.role_stack.setCurrentIndex(1)
            self.edit_order_btn.show()
            self.orders_button.show()
            self.add_order_button.show()
            self.edit_order_button.show()
            self.cart_table.setVisible(True)
            self.cart_controls_widget.setVisible(True)
            self.btn_page3.setVisible(True)
        elif self.role_id == 2:
            # Менеджер — показать кнопки менеджера, скрыть админские
            self.role_stack.setCurrentIndex(0)
            self.edit_order_btn.hide()
            self.orders_button.show()
            self.add_order_button.show()
            self.edit_order_button.hide()
            self.cart_table.setVisible(True)
            self.cart_controls_widget.setVisible(True)
            self.btn_page3.setVisible(True)
        else:
            # Гость — скрыть всё
            self.edit_order_btn.hide()
            self.orders_button.hide()
            self.add_order_button.hide()
            self.edit_order_button.hide()
            self.cart_table.setVisible(False)
            self.cart_controls_widget.setVisible(False)
            self.btn_page3.setVisible(False)

        print("Orders button visible:", self.orders_button.isVisible())
        print("Add button visible:", self.add_order_button.isVisible())
        print("Edit button visible:", self.edit_order_button.isVisible())

    def showEvent(self, event):
        super().showEvent(event)
        self.setup_role_interface()



    def handle_logout_click(self):
        if getattr(self, "_logged_out", False) or getattr(self, "_dialog_open", False):
            return
        self._dialog_open = True

        confirmed = show_warning_confirm(self, "Вы уверены, что хотите выйти?")
        self._dialog_open = False

        if confirmed:
            self._logged_out = True
            self._skip_close_confirm = True
            from app.login_window import LoginWindow

            self.auth_screen = LoginWindow(db=self.db)
            self.auth_screen.show()
            self.close()

    def show_admin_panel(self):
        stats = self.orders_repo.get_admin_stats()
        if stats:
            total_users, total_products, total_sales = stats
            u_count: Any = total_users if isinstance(total_users, (tuple, list)) else total_users
            p_count: Any = total_products if isinstance(total_products, (tuple, list)) else total_products
            raw_sales: Any = total_sales if isinstance(total_sales, (tuple, list)) else total_sales

            u_final = int(u_count) if u_count is not None else 0
            p_final = int(p_count) if p_count is not None else 0
            s_sum = float(raw_sales) if raw_sales is not None else 0.0

            show_info(
                self,
                f"📊 **Сводная статистика базы данных:**\n\n"
                f"👤 Всего пользователей в системе: {u_final}\n"
                f"🎙️ Всего подкастов в каталоге: {p_final}\n"
                f"💰 Общая сумма продаж: {s_sum:.2f} ₽",
                title="Админ-панель — Статистика системы",
            )
        else:
            show_error(self, "Не удалось получить статистику из СУБД!")

    def show_manager_panel(self):
        orders = self.orders_repo.get_all_orders_for_manager()
        if not orders:
            show_info(
                self,
                "В системе пока нет оформленных заказов.",
                title="Панель менеджера",
            )
            return

        orders_text = "📋 **Лог продаж системы (Заказы):**\n\n"
        for order in orders:
            o_id, o_date, l_name, f_name, total_sum = order
            t_sum: Any = total_sum if isinstance(total_sum, (tuple, list)) else total_sum
            f_sum = float(t_sum) if t_sum is not None else 0.0
            orders_text += (
                f"🔹 Заказ №{o_id} от {o_date} — Клиент: {l_name} {f_name}. — Сумма: {f_sum:.2f} ₽\n"
            )

        show_info(self, orders_text, title="Панель менеджера — Список заказов")

    def buy_podcast_mock(self):
        show_info(
            self,
            "Функция оформления заказа запущена! База PostgreSQL проверена.",
            title="Покупка",
        )


    def open_add_order_dialog(self):
        dialog = AddOrderDialog(self.db, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.switch_page(2)
            self.load_orders()

    def open_edit_order_dialog(self):
        row = self.orders_table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Внимание", "Сначала выберите заказ в таблице!")
            return

        item = self.orders_table.item(row, 0)
        if item is None:
            return
        order_id = item.data(Qt.ItemDataRole.UserRole)

        dialog = EditOrderDialog(self.db, order_id, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.load_orders()





    def delete_order(self):
        row = self.orders_table.currentRow()
        order_id = None
        if row >= 0:
            item = self.orders_table.item(row, 0)
            if item is not None:
                order_id = item.data(Qt.ItemDataRole.UserRole)

        if not order_id:
            QMessageBox.warning(self, "Ошибка", "Выберите заказ")
            return

        reply = QMessageBox.question(
            self,
            "Удаление",
            "Вы уверены, что хотите удалить заказ?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        conn = self.db.get_connection()
        if conn is None:
            QMessageBox.critical(self, "Ошибка БД", "Нет соединения с базой данных!")
            return

        cursor = None
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM order_items WHERE order_id = %s", (order_id,))
            cursor.execute("DELETE FROM orders WHERE order_id = %s", (order_id,))
            conn.commit()

            QMessageBox.information(self, "Успех", "Заказ удалён!")
            self.order_details_table.setRowCount(0)
            self.order_total_label.setText("Итого: 0 ₽")
            self.load_orders()
        except psycopg2.errors.ForeignKeyViolation:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка", "Заказ нельзя удалить: в нём есть позиции")
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка БД", f"Не удалось удалить заказ:\n{e}")
        finally:
            if cursor:
                cursor.close()
            self.db.release_connection(conn)







