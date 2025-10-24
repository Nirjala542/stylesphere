from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib import messages
from django.http import JsonResponse
from django.urls import reverse
import json
from .models import Category, Product, Cart, Profile, Order, OrderItem
from .forms import UserEditForm, ProfileEditForm


def home(request):
    products = Product.objects.filter(available=True)
    categories = Category.objects.all()
    return render(request, 'store/home.html', {
        'products': products,
        'categories': categories
    })

def product_detail(request, slug):
    product = get_object_or_404(Product, slug=slug, available=True)
    categories = Category.objects.all() # Also pass categories to product_detail
    return render(request, 'store/product_detail.html', {'product': product, 'categories': categories})

def category_products(request, slug):
    category = get_object_or_404(Category, slug=slug)
    products = Product.objects.filter(category=category, available=True)
    categories = Category.objects.all() # Also pass categories to category_products
    return render(request, 'store/category_products.html', {
        'category': category,
        'products': products,
        'categories': categories
    })

@login_required
def add_to_cart(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    cart_item, created = Cart.objects.get_or_create(
        user=request.user,
        product=product
    )
    if not created:
        cart_item.quantity += 1
        cart_item.save()
    return redirect('cart')

@login_required
def remove_from_cart(request, cart_item_id):
    cart_item = get_object_or_404(Cart, id=cart_item_id, user=request.user)
    cart_item.delete()
    return redirect('cart')

@login_required
def update_cart_quantity(request, cart_item_id):
    if request.method == 'POST':
        cart_item = get_object_or_404(Cart, id=cart_item_id, user=request.user)
        quantity = int(request.POST.get('quantity', 1))
        if quantity > 0:
            cart_item.quantity = quantity
            cart_item.save()
        else:
            cart_item.delete()
    return redirect('cart')

@login_required
def cart(request):
    cart_items = Cart.objects.filter(user=request.user)
    total = sum(item.product.price * item.quantity for item in cart_items)
    item_count = sum(item.quantity for item in cart_items)
    
    if request.method == 'POST':
        # Expect JSON body with optional full_name, email, address, phone, total_amount
        try:
            payload = json.loads(request.body.decode('utf-8') or '{}')
        except Exception:
            payload = {}

        full_name = payload.get('full_name') or request.user.get_full_name() or request.user.username
        email = payload.get('email') or request.user.email
        address = payload.get('address') or 'Not provided'
        phone = payload.get('phone') or ''

        # Prefer provided total_amount; otherwise compute server-side for safety
        try:
            total_amount = float(payload.get('total_amount')) if payload.get('total_amount') is not None else None
        except (ValueError, TypeError):
            total_amount = None

        if total_amount is None:
            total_amount = sum(item.product.price * item.quantity for item in cart_items)

        # Create the order
        order = Order.objects.create(
            user=request.user,
            full_name=full_name,
            email=email,
            address=address,
            phone=phone,
            total_amount=total_amount,
            status='processing'
        )

        # Create order items from cart
        for cart_item in cart_items:
            OrderItem.objects.create(
                order=order,
                product=cart_item.product,
                price=cart_item.product.price,
                quantity=cart_item.quantity
            )

        # Clear the cart
        cart_items.delete()

        messages.success(request, 'Order placed successfully! You can view it in your order history.')
        return JsonResponse({
            'success': True,
            'message': 'Order placed successfully!',
            'redirect_url': request.build_absolute_uri(reverse('orders'))
        })
    
    return render(request, 'store/cart.html', {
        'cart_items': cart_items,
        'total': total,
        'item_count': item_count
    })

@login_required
def payment(request):
    cart_items = Cart.objects.filter(user=request.user)
    total = sum(item.product.price * item.quantity for item in cart_items)
    
    if request.method == 'POST':
        # Create the order
        order = Order.objects.create(
            user=request.user,
            full_name=request.POST.get('full_name'),
            email=request.POST.get('email'),
            address=request.POST.get('address'),
            phone=request.POST.get('phone'),
            total_amount=total,
            status='processing'
        )
        
        # Create order items from cart
        for cart_item in cart_items:
            OrderItem.objects.create(
                order=order,
                product=cart_item.product,
                price=cart_item.product.price,
                quantity=cart_item.quantity
            )
        
        # Clear the cart
        cart_items.delete()
        
        messages.success(request, 'Order placed successfully!')
        return redirect('order_history')
    
    return render(request, 'store/payment.html', {
        'cart_items': cart_items,
        'total': total
    })

def user_login(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        
        if username and password:
            user = authenticate(request, username=username, password=password)
            if user:
                login(request, user)
                messages.success(request, f'Welcome back, {user.first_name or user.username}!')
                return redirect('home')
            else:
                messages.error(request, 'Invalid username or password.')
        else:
            messages.error(request, 'Please fill in all fields.')
    
    return render(request, 'store/login.html')

def user_signup(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        password1 = request.POST.get('password1')
        password2 = request.POST.get('password2')
        
        if password1 != password2:
            messages.error(request, 'Passwords do not match.')
        elif User.objects.filter(username=username).exists():
            messages.error(request, 'Username already exists.')
        elif User.objects.filter(email=email).exists():
            messages.error(request, 'Email already registered.')
        else:
            user = User.objects.create_user(
                username=username,
                email=email,
                first_name=first_name,
                last_name=last_name,
                password=password1
            )
            login(request, user)
            messages.success(request, f'Welcome to StyleSphere, {first_name}!')
            return redirect('home')
    
    return render(request, 'store/signup.html')

def user_logout(request):
    logout(request)
    messages.success(request, 'You have been logged out successfully.')
    return redirect('home')

@login_required
def profile(request):
    user_profile = request.user.profile
    
    if request.method == 'POST':
        user_form = UserEditForm(instance=request.user, data=request.POST)
        profile_form = ProfileEditForm(instance=request.user.profile, data=request.POST, files=request.FILES)
        
        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            profile_form.save()
            messages.success(request, 'Your profile was successfully updated!')
            return redirect('profile')
        else:
            messages.error(request, 'Please correct the error below.')
    else:
        user_form = UserEditForm(instance=request.user)
        profile_form = ProfileEditForm(instance=request.user.profile)

    # Determine the avatar URL to pass to the template
    avatar_to_display = None
    if user_profile.avatar:
        avatar_to_display = user_profile.avatar.url
    elif user_profile.gender == 'Male':
        avatar_to_display = 'images/avatars/male.png' # This is a static file path
    elif user_profile.gender == 'Female':
        avatar_to_display = 'images/avatars/female.png' # This is a static file path
    else:
        avatar_to_display = 'images/avatars/placeholder.png' # Default static placeholder path

    # Get user stats and recent orders
    orders = Order.objects.filter(user=request.user).order_by('-created_at')
    orders_count = orders.count()
    recent_orders = orders[:3]  # Get last 3 orders
    cart_items_count = Cart.objects.filter(user=request.user).count()

    return render(request, 'store/profile.html', {
        'user_profile': user_profile, 
        'avatar_to_display': avatar_to_display, 
        'user_form': user_form, 
        'profile_form': profile_form,
        'orders_count': orders_count,
        'cart_items_count': cart_items_count,
        'recent_orders': recent_orders
    })

@login_required
def order_history(request):
    orders = Order.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'store/order_history.html', {'orders': orders})


@login_required
def order_detail(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    if request.method == 'POST':
        # Allow user to update contact/address for their order
        address = request.POST.get('address', '').strip()
        phone = request.POST.get('phone', '').strip()
        full_name = request.POST.get('full_name', '').strip()
        changed = False
        if full_name and full_name != order.full_name:
            order.full_name = full_name
            changed = True
        if address and address != order.address:
            order.address = address
            changed = True
        if phone and phone != order.phone:
            order.phone = phone
            changed = True
        if changed:
            order.save()
            messages.success(request, 'Order contact details updated.')
        else:
            messages.info(request, 'No changes made to order details.')
        return redirect('order_detail', order_id=order.id)

    return render(request, 'store/order_detail.html', {'order': order})


@login_required
def orders_page(request):
    """Legacy/alternate orders page named `orders.html` per request.
    Shows all orders for the logged-in user."""
    orders = Order.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'store/orders.html', {'orders': orders})
