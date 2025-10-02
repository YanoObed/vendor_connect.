

// if (window.jQuery) {
  $(function () {
    console.log("✅ DOM ready with jQuery");
    $(document).ready(function() {
    console.log("🔥 cart.js loaded");
    $('.add-to-cart-btn').on('click', function(e) {
        e.preventDefault();
        var $btn = $(this);
        var $spinner = $btn.find('.cart-spinner');
        var $icon = $btn.find('.cart-icon');
        var productId = $btn.data('product-id');
        var vendorProductId = $btn.data('vendor-product-id');


        $spinner.show();
        $icon.hide();
        $btn.prop('disabled', true);

        $.ajax({
            url: '/cart/add/', // Update this URL to your actual add-to-cart endpoint
            method: 'POST',
            data: {
                product_id: productId,
                vendor_product_id: vendorProductId,
                csrfmiddlewaretoken: window.CSRF_TOKEN // Make sure this is set in your template
            },
            success: function(response) {
                // Update cart count in navbar
                var $cartCount = $('#cart-count');
                $cartCount.text(response.cart_count);
                if (parseInt(response.cart_count) > 0) {
                    $cartCount.removeClass('d-none').show();
                } else {
                    $cartCount.addClass('d-none').hide();
                }
                // Optionally show a toast/notification
                toastr.success('Product added to cart successfully!');
            },
            error: function() {
                toastr.error('Failed to add product to cart. Please try again.');
            },
            complete: function() {
                // 🔥 RE-CAPTURE the button and elements INSIDE the complete
        var $btn = $('.add-to-cart-btn[data-product-id="' + productId + '"][data-vendor-product-id="' + vendorProductId + '"]');
        var $spinner = $btn.find('.cart-spinner');
        var $icon = $btn.find('.cart-icon');

                $spinner.hide();
                $icon.show();
                $btn.prop('disabled', false);
            }
        });
    });
    $("body").on("click", ".remove-cart-item", function (e) {
    e.preventDefault();
    
    
    const button = $(this);
    const vendorProductId = button.data("vendor-product-id");
    const url = button.data("url");
    console.log("Sending delete request to,1", url);

    if (!vendorProductId || !url) {
      toastr.error("Invalid product information.");
      return;
    }

    // Spinner (disable button and show loading icon)
    const originalIcon = button.find("i").attr("class");
    button.prop("disabled", true);
    button.find("i").removeClass().addClass("fa fa-spinner fa-spin");

    console.log("Sending delete request to, 2", url);


    $.ajax({
      url: url,
      type: "POST",
      data: JSON.stringify({ vendor_product_id: vendorProductId }),
      contentType: "application/json",
      headers: {
        "X-CSRFToken": getCSRFToken()
      },
      success: function (data) {
        if (data.success) {
          toastr.success(data.message || "Item removed");
          // Remove the entire item card from DOM
          button.closest(".cart-item-card").fadeOut(300, function () {
            $(this).remove();
            location.reload(); // Refresh totals and count
          });
        } else {
          toastr.error(data.message || "Failed to remove item.");
          button.prop("disabled", false);
          button.find("i").removeClass().addClass(originalIcon);
        }
      },
      error: function (xhr) {
        toastr.error("Error removing item.");
        button.prop("disabled", false);
        button.find("i").removeClass().addClass(originalIcon);
      }
    });
  });

  function getCSRFToken() {
    const inputToken = document.querySelector('[name=csrfmiddlewaretoken]');
    if (inputToken) return inputToken.value;
    return window.CSRF_TOKEN || '';
}


});
  });
// } else {
//   console.error("❌ jQuery is not loaded before cart.js");
// }
