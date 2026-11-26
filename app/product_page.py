# -*- coding: utf-8 -*-
import os
import shutil
import uuid
import psycopg2
from psycopg2 import errors
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel,
    QMessageBox, QPushButton, QSpinBox, QVBoxLayout, QWidget
)
from PySide6.QtCore import Qt, QStandardPaths
from PySide6.QtGui import QPixmap
from styles import BUTTON_STYLE, COMBO_STYLE, PAGE_TITLE_STYLE
from utils.image_loader import load_cover, _PIXMAP_CACHE


class ProductPage(QWidget):
    def __init__(self, orders_repo=None):
        super().__init__()
        self.orders_repo = orders_repo
        self._setup_ui()

    def _setup_ui(self):
        product_layout = QVBoxLayout(self)
        product_layout.setContentsMargins(15, 15, 15, 15)
        lbl_prod = QLabel("Карточка подкаста")
        lbl_prod.setStyleSheet(PAGE_TITLE_STYLE)
        product_layout.addWidget(lbl_prod)
        product_layout.addStretch()


class ProductCard(QDialog):
    def __init__(self, product_id, parent=None):
        super().__init__(parent)
        self.product_id = product_id
        self.current_name = ""
        self.current_price = 0.0

        # Получаем объект Database из родителя (CatalogPage или MainWindow)
        self.db = getattr(parent, "db", None)
        if self.db is None and parent is not None:
            repo = getattr(parent, "products_repo", None)
            self.db = getattr(repo, "db", None)

        self.setWindowTitle("Карточка товара")
        self.resize(420, 480)
        self.setStyleSheet("QDialog { background-color: #FFFFFF; font-family: Calibri; }")
        self.setup_ui()
        self.load_product(product_id)

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)

        # Изображение товара
        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.image_label)

        # Кнопка загрузки изображения
        self.load_image_button = QPushButton("Загрузить изображение")
        self.load_image_button.setStyleSheet(BUTTON_STYLE)
        self.load_image_button.clicked.connect(self.load_image)
        layout.addWidget(self.load_image_button)

        # Наименование
        self.name_label = QLabel(f"Товар ID {self.product_id}")
        self.name_label.setWordWrap(True)
        self.name_label.setStyleSheet("font-size: 17px; font-weight: bold; color: #1A237E;")
        self.name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.name_label)

        # Цена и остаток
        self.price_label = QLabel("Цена: 0.00 ₽")
        self.price_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #2E7D32;")
        self.price_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.price_label)

        # Описание
        self.description_label = QLabel("")
        self.description_label.setWordWrap(True)
        self.description_label.setStyleSheet("font-size: 13px; color: #546E7A;")
        self.description_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.description_label)

        # Выбор варианта
        variant_label = QLabel("Выберите вариант:")
        variant_label.setStyleSheet("font-size: 13px; font-weight: bold; color: #2C3E50;")
        layout.addWidget(variant_label)

        self.variant_combo = QComboBox()
        self.variant_combo.setStyleSheet(COMBO_STYLE)
        self.variant_combo.addItems(["Выпуск 1", "Выпуск 2", "Выпуск 3"])
        layout.addWidget(self.variant_combo)

        # Выбор количества (QSpinBox)
        qty_layout = QHBoxLayout()
        qty_label = QLabel("Количество:")
        qty_label.setStyleSheet("font-size: 13px; font-weight: bold; color: #2C3E50;")
        qty_layout.addWidget(qty_label)

        self.quantity_spin = QSpinBox()
        self.quantity_spin.setMinimum(1)
        self.quantity_spin.setStyleSheet("padding: 4px; font-size: 13px;")
        qty_layout.addWidget(self.quantity_spin)
        qty_layout.addStretch()
        layout.addLayout(qty_layout)

        layout.addStretch()

        # Кнопки
        buttons_layout = QHBoxLayout()
        self.add_button = QPushButton("Добавить в корзину")
        self.add_button.setStyleSheet(BUTTON_STYLE)
        self.add_button.clicked.connect(self.add_selected_to_cart)
        buttons_layout.addWidget(self.add_button)

        # Задание 1.1: Кнопка «Удалить»
        self.delete_button = QPushButton("Удалить")
        self.delete_button.setStyleSheet(BUTTON_STYLE)
        self.delete_button.clicked.connect(self.delete_product)
        buttons_layout.addWidget(self.delete_button)

        close_btn = QPushButton("Закрыть")
        close_btn.setStyleSheet(BUTTON_STYLE)
        close_btn.clicked.connect(self.accept)
        buttons_layout.addWidget(close_btn)

        layout.addLayout(buttons_layout)


                # Скрываем кнопки действий для Гостя
        parent_obj = self.parent()
        role_id = getattr(parent_obj, "role_id", None)
        if role_id is None and isinstance(parent_obj, QWidget):
            role_id = getattr(parent_obj.window(), "role_id", None)

        if role_id is None:
            self.load_image_button.setVisible(False)
            self.add_button.setVisible(False)
            self.delete_button.setVisible(False)


    def load_product(self, product_id):
        if self.db is None:
            QMessageBox.critical(self, "Ошибка", "Нет подключения к базе данных")
            return

        conn = self.db.get_connection()
        if conn is None:
            QMessageBox.critical(self, "Ошибка", "Не удалось получить соединение с БД")
            return

        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT p.name, p.price, p.description, p.image_path,
                       COALESCE(SUM(si.quantity), 0) AS total_quantity
                FROM products p
                LEFT JOIN stock_items si ON p.product_id = si.product_id
                WHERE p.product_id = %s
                GROUP BY p.product_id
            """, (product_id,))
            product = cursor.fetchone()
            cursor.close()

            if product is None:
                QMessageBox.critical(self, "Ошибка", "Товар не найден")
                return

            name, price, description, image_path, total_quantity = product
            self.current_name = str(name)
            self.current_price = float(price)

            self.name_label.setText(self.current_name)
            self.price_label.setText(f"Цена: {self.current_price:.2f} ₽ (Остаток: {int(total_quantity)})")
            self.description_label.setText(str(description) if description else "Описание отсутствует")

            pixmap = load_cover(image_path if image_path else None)
            if not pixmap.isNull():
                pixmap = pixmap.scaled(
                    150, 150,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
            self.image_label.setPixmap(pixmap)

            qty = int(total_quantity)
            if qty <= 0:
                self.quantity_spin.setMinimum(0)
                self.quantity_spin.setMaximum(0)
                self.add_button.setEnabled(False)
                self.add_button.setText("Нет в наличии")
            else:
                self.quantity_spin.setMinimum(1)
                self.quantity_spin.setMaximum(qty)

        except psycopg2.Error as e:
            QMessageBox.critical(self, "Ошибка БД", f"Ошибка загрузки товара: {e}")
        finally:
            self.db.release_connection(conn)

    def load_image(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Выберите изображение", "", "Images (*.png *.jpg *.jpeg)"
        )
        if not file_path:
            return

        pixmap = QPixmap(file_path)
        if pixmap.isNull():
            QMessageBox.warning(self, "Ошибка", "Выбранный файл не является корректным изображением")
            return

        if self.db is None:
            QMessageBox.critical(self, "Ошибка", "Нет подключения к базе данных")
            return

        app_data_dir = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
        images_dir = os.path.join(app_data_dir, "images")
        os.makedirs(images_dir, exist_ok=True)

        ext = os.path.splitext(file_path)[1].lower()
        new_filename = f"{uuid.uuid4()}{ext}"
        dest_path = os.path.join(images_dir, new_filename)

        try:
            shutil.copy2(file_path, dest_path)
        except OSError as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось скопировать файл: {e}")
            return

        conn = self.db.get_connection()
        if conn is None:
            if os.path.exists(dest_path):
                os.remove(dest_path)
            QMessageBox.critical(self, "Ошибка", "Не удалось получить соединение с БД")
            return

        try:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE products SET image_path = %s WHERE product_id = %s",
                (dest_path, self.product_id)
            )
            conn.commit()
            cursor.close()
        except psycopg2.Error as e:
            conn.rollback()
            if os.path.exists(dest_path):
                os.remove(dest_path)
            QMessageBox.critical(self, "Ошибка БД", f"Ошибка обновления БД: {e}")
            return
        finally:
            self.db.release_connection(conn)

        _PIXMAP_CACHE[dest_path] = pixmap
        scaled_pixmap = pixmap.scaled(
            150, 150,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        self.image_label.setPixmap(scaled_pixmap)
        QMessageBox.information(self, "Успех", "Изображение успешно обновлено")

    def add_selected_to_cart(self):
        quantity = self.quantity_spin.value()
        if quantity <= 0:
            QMessageBox.warning(self, "Внимание", "Товара нет в наличии")
            return

        target = self.window()
        add_func = getattr(target, "add_to_cart", None)

        if not callable(add_func):
            parent_obj = self.parent()
            if isinstance(parent_obj, QWidget):
                target = parent_obj.window()
                add_func = getattr(target, "add_to_cart", None)

        if callable(add_func):
            add_func(self.current_name, quantity, self.current_price, self.product_id)
            QMessageBox.information(self, "Корзина", f"Товар «{self.current_name}» добавлен в корзину!")
            self.accept()
        else:
            QMessageBox.warning(self, "Ошибка", "Не удалось найти таблицу корзины в главном окне")

    # Задание 2.1: Удаление товара с обработкой ForeignKeyViolation
    def delete_product(self):
        reply = QMessageBox.question(
            self,
            "Подтверждение",
            "Удалить товар?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        if self.db is None:
            QMessageBox.critical(self, "Ошибка", "Нет подключения к базе данных")
            return

        conn = self.db.get_connection()
        if conn is None:
            QMessageBox.critical(self, "Ошибка", "Не удалось получить соединение с БД")
            return

        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM stock_items WHERE product_id = %s", (self.product_id,))
            cursor.execute("DELETE FROM products WHERE product_id = %s", (self.product_id,))
            conn.commit()
            cursor.close()


            # Обновляем каталог через родителя или главное окно
            parent_obj = self.parent()
            load_func = getattr(parent_obj, "load_products", None)
            if callable(load_func):
                load_func()
            else:
                win_load = getattr(self.window(), "load_products", None)
                if callable(win_load):
                    win_load()

            QMessageBox.information(self, "Успех", "Товар удалён")
            self.accept()

        except errors.ForeignKeyViolation:
            conn.rollback()
            QMessageBox.warning(self, "Ошибка", "Товар нельзя удалить: он есть в заказах")
        except psycopg2.Error as e:
            conn.rollback()
            QMessageBox.critical(self, "Ошибка БД", f"Ошибка при удалении товара: {e}")
        finally:
            self.db.release_connection(conn)
