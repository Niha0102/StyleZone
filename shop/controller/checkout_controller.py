from django.shortcuts import render, redirect
from django.db import transaction

from shop.model.order_model import Order
from shop.model.order_item_model import OrderItem
from shop.model.product_model import Product
from shop.model.user_model import User
from shop.model.cart_model import Cart
from shop.model.cart_item_model import CartItem

from shop.dao.implementation.order_dao import OrderDAO


def checkout(request):

    # Check logged-in user
    user_id = request.session.get('user_id')

    if not user_id:
        return redirect('login')

    user = User.objects.filter(
        user_id=user_id
    ).first()

    if not user:
        return redirect('login')

    cart = Cart.objects.filter(
        user_id=user_id
    ).first()

    if not cart:
        return redirect('cart')

    cart_items = list(CartItem.objects.filter(
        cart_id=cart.cart_id
    ))

    if not cart_items:
        return redirect('cart')

    # Batch fetch products in a single query
    product_ids = [item.product_id for item in cart_items]
    products_map = {
        p.product_id: p
        for p in Product.objects.filter(product_id__in=product_ids).defer('description')
    }

    # Prepare checkout items
    checkout_items = []
    total = 0

    for item in cart_items:
        product = products_map.get(item.product_id)
        if not product:
            continue

        subtotal = item.quantity * item.unit_price

        checkout_items.append({
            'cart_item': item,
            'product': product,
            'subtotal': subtotal
        })

        total += subtotal

    # ================================
    # Place Order
    # ================================

    if request.method == 'POST':

        full_name = request.POST.get('full_name', '')
        phone = request.POST.get('phone', '')
        address = request.POST.get('address', '')
        city = request.POST.get('city', '')
        payment_method = request.POST.get('payment_method', '')

        delivery_address = (
            full_name
            + ', '
            + phone
            + ', '
            + address
            + ', '
            + city
        )

        with transaction.atomic():
            # Create Order
            order = OrderDAO.create_order(
                user_id=user_id,
                total_amount=total,
                payment_method=payment_method,
                delivery_address=delivery_address
            )

            # Create Order Items using batch-loaded products
            for item in cart_items:
                product = products_map.get(item.product_id)
                if not product:
                    continue

                subtotal = item.quantity * item.unit_price

                OrderDAO.create_order_item(
                    order_id=order.order_id,
                    product_id=product.product_id,
                    product_name=product.product_name,
                    size_label=item.size_label,
                    quantity=item.quantity,
                    unit_price=item.unit_price,
                    subtotal=subtotal
                )

            # Clear cart
            CartItem.objects.filter(cart_id=cart.cart_id).delete()

        # Go to success page
        return redirect(
            'order_success',
            order_id=order.order_id
        )

    return render(
        request,
        'shop/checkout.html',
        {
            'user': user,
            'cart_items': checkout_items,
            'total': total
        }
    )